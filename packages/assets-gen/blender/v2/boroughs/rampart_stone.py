"""Meter-long masonry curtains. +X is along the run; neither side is a back.
A soldier can walk the upper course. The identifying paint is a socket tile,
not a row of fluttering flags. All the masonry bonds continue over bay seams.
"""
from dataclasses import dataclass

from bastion_standards import badge
from rampart_bond import bed, block, loophole


@dataclass(frozen=True)
class Order:
    wall: str
    foot: str
    cap: str
    string: str
    accent: str
    parapet: str


ORDERS = {
    'steppe_nomad': Order('sill', 'stone', 'quarry', 'sill', 'reed', 'hide'),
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


def seal(k, style, sign, y, z, scale):
    """A flush glazed shield on a darker surround. Point the motif outwards."""
    def panel(points, m, radius, lift):
        relief = .021 if m == 'gold' else .007
        face = [(-sign*a*radius, sign*(y+lift-relief), z+b*radius) for a,b in points]
        k.extrude(face, (0.,sign*relief,0.), m)

    back = [(-1., 1.), (-1., -.36), (0., -1.23), (1., -.36), (1., 1.)]
    panel(back, 'gold', 1.15*scale, .003)
    panel(back, 'team', scale, .008)
    badge(style, lambda p: panel(p, 'linen', scale*.68, .013))


def walk(k, order, z, width=.63):
    # Leave shadowed returns between the projecting corbels. The backing
    # face remains uninterrupted where the neighbour meets the next bay.
    for s in (-1, 1):
        for x in (-.37, -.131, .113, .362):
            slope(k, z-.179, z-.051, .046, .135, order.foot,
                  x=x, w=.056, top=.097, y=s*(width*.5-.074))
    slope(k,z-.066,z-.032,width-.108,width-.008,order.foot)
    k.box((0, 0, z-.016), (1., width+.031, .032), order.string)
    edges = (-.5,-.32,-.036,.207,.5)
    for i,(p,q) in enumerate(zip(edges,edges[1:])):
        block(k,p,q,z,z+.031,width+.033,width+.01,
              order.cap if i % 3 else 'quarry', wear=.005,seated=True)


def coping(k, order, x, y, z, w):
    """Short overlapping courses of pantiles, bedded on a pitched cap."""
    slope(k, z-.006, z+.04, .184, .026, order.accent, x=x, w=w, y=y)
    for i in range(5):
        u=x+(i-2)*w*.19
        for s in (-1,1):
            k.beam((u,y,z+.044), (u,y+s*.092,z-.003), .018,.017,order.accent)
    k.beam((x-w*.506,y,z+.045), (x+w*.506,y,z+.045), .038,.024,order.accent, bevel=True)


def dovetail(k, x, y, z, order):
    """A forked guard merlon, reserved for the western gatehouse.
    Two short drip caps and a sloping throat leave the sky between them."""
    profile = [(-.175,.121),(.175,.121),(.151,.274),(.069,.274),
               (0.,.189),(-.069,.274),(-.151,.274)]
    k.extrude([(x+a,y+.079,z+b) for a,b in profile],(0.,-.158,0.),order.wall)
    for sign in (-1,1):
        u,v = sorted((x+.067*sign,x+.161*sign))
        block(k,u,v,z+.268,z+.305,.184,.152,order.cap,wear=.009,y=y,seated=True)
        k.beam((x,y,z+.198),(x+.076*sign,y,z+.291),.171,.021,order.cap)


def crown(k, order, s, top, gate=False):
    """A walk between two parapets. The end of a merlon is splayed to
    widen the field of view. No unbroken stack of coloured boxes."""
    y = s*.241
    key = order.parapet
    k.box((0, y, top+.067), (1., .128, .072), order.wall)
    k.box((0, y, top+.115), (1., .146, .024), order.cap)
    for x in (-.25, .25):
        if key == 'notch' and gate:
            dovetail(k,x,y,top,order)
        elif key == 'saw':
            # Two rakes around the stepped, limewashed crown of a sand fort.
            block(k,x-.18,x+.18,top+.124,top+.197,.158,.146,order.cap,y=y)
            slope(k,top+.193,top+.298,.141,.101,order.cap,x=x,w=.246,top=.147,y=y)
            block(k,x-.057,x+.057,top+.133,top+.165,.165,.164,order.accent,wear=.005,y=y)
        elif key == 'step':
            slope(k,top+.122,top+.212,.166,.137,order.cap,x=x,w=.377,top=.267,y=y)
            block(k,x-.104,x+.104,top+.208,top+.301,.147,.121,order.wall,y=y)
            k.box((x,y,top+.249),(.095,.157,.075),order.accent)
        elif key == 'clamp':
            slope(k,top+.126,top+.316,.167,.142,order.foot,x=x,w=.376,top=.244,y=y)
            block(k,x-.135,x+.135,top+.298,top+.333,.176,.16,order.accent,wear=.007,y=y)
            k.box((x,y,top+.205),(.081,.181,.149),'iron')
            k.box((x,y,top+.209),(.031,.192,.026),'gold')
        else:
            tile = key in ('tile','schist')
            w = .286 if key == 'schist' else .316
            block(k,x-w/2,x+w/2,top+.121,top+.261,.155,.132,
                  order.wall, wear=.014,y=y,seed=s)
            if tile:
                k.box((x,y,top+.259),(w+.008,.147,.024),order.string)
                coping(k,order,x,y,top+.273,w+.033)
            else:
                # Narrow breast shield, a drip below its worn coping.
                slope(k,top+.241,top+.286,.139,.187,order.wall,x=x,w=.281,top=.33,y=y)
                block(k,x-.167,x+.167,top+.282,top+.327,.192,.127,order.cap,y=y,wear=.009)


def curtain(k, order):
    key = order.parapet
    # Larger headers at the base, pitched and drained towards the field.
    bed(k,order,.022,.151,.752,.721,(-.146,.278),foot=True,wear=.016)
    bed(k,order,.151,.264,.699,.589,(-.361,-.092,.235),wear=.013,bridge=True)
    bed(k,order,.264,.373,.577,.514,(-.137,.194,.391))
    k.box((0.,0.,.393), (1.,.542,.04), order.string)
    bed(k,order,.413,.524,.49,.485,(-.34,-.041,.25),bridge=True)
    loophole(k,order)
    bed(k,order,.784,.887,.49,.491,(-.357,.012,.325),bridge=True)
    if key == 'tile':
        for x in (-.423,.423):
            slope(k,.126,.914,.702,.513,'sill',x=x,w=.124,top=.076)
            k.box((x,0.,.796),(.111,.56,.055),order.string)
        k.box((0.,0.,.856),(.987,.523,.034),order.cap)
    elif key == 'clamp':
        for x in (-.361,.361):
            slope(k,.126,.923,.728,.56,'iron',x=x,w=.165,top=.106)
            for z, depth in ((.274,.72),(.757,.619)):
                k.box((x,0.,z),(.174,depth,.049),order.accent)
                for s in (-1,1):
                    k.box((x,s*depth*.5,z),(.042,.028,.037),'gold')
    elif key == 'saw':
        k.box((0.,0.,.847),(.988,.528,.029),order.accent)
        for x in (-.394,.394):
            slope(k,.094,.901,.747,.505,order.cap,x=x,w=.174,top=.117)
    elif key == 'step':
        for x in (-.416,.416):
            slope(k,.238,.837,.638,.516,order.cap,x=x,w=.145,top=.105)
            k.box((x,0.,.704),(.141,.56,.081),'turquoise')
    elif key == 'schist':
        for z in (.486,.825):
            k.box((0.,0.,z),(.992,.505,.032),order.string)
    walk(k,order,.953)
    for s in (-1,1):
        crown(k,order,s,.953)
        # Only the gate wears a crest. In the curtain a single blue-glazed
        # stone is let into the ledge beneath the firing slot.
        k.box((-.17,.274*s,.506),(.121,.013,.029),'team')


def build(k, style, role):
    order = ORDERS[style]
    if role == 'stone_wall':
        curtain(k, order)
    else:
        from rampart_gates import passage
        passage(k, style, order)
