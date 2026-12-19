"""One true passage per gate bay. No painted tunnel, stretched keystone or
loose bars across the path. The client repeats rigid bays for long gates.
"""
from math import cos, sin, pi
from rampart_stone import crown, seal, slope, walk


def jambs(k, order):
    key = order.parapet
    for sign in (-1, 1):
        x = sign*.451
        k.box((x, 0, .711), (.098, .574, .574), order.wall)
        k.box((sign*.433, 0, .109), (.134, .721, .174), order.foot)
        slope(k, .196, .378, .701, .602, order.wall, x=.437*sign, w=.126)
        k.box((sign*.435, 0, .401), (.13, .653, .046), order.string)
        k.box((sign*.432, 0, 1.044), (.136, .661, .092), order.cap)
        for s in (-1, 1):
            # One reveal of the open gate leaf against each inner wall.
            k.box((sign*.391, s*.128, .583), (.045, .243, .966), 'oak')
            for z in (.242, .824):
                k.box((sign*.366, s*.128, z), (.021, .238, .046), 'iron')
                k.box((sign*.353, s*.187, z), (.013, .034, .028), 'gold')
            # The pilaster rises from the battered shoe into a spring block.
            if key in ('saw', 'schist'):
                k.drum((x, s*.302, .418), .048, .041, .591, 8, order.cap)
                for z in (.454, .964):
                    k.drum((x, s*.302, z), .048, .048, .03, 8, order.accent)
            elif key in ('pine', 'tile', 'clamp'):
                post = 'tar' if key == 'pine' else 'iron' if key == 'clamp' else 'oxblood'
                k.box((x, s*.305, .708), (.073, .078, .579), post)
                for z in (.483, .92):
                    k.box((x, s*.307, z), (.09, .096, .054), order.accent)
                    k.box((x, s*.355, z), (.034, .024, .034), 'gold')
            elif key == 'step':
                k.box((x, s*.287, .696), (.075, .05, .583), 'fossil')
                for z, mat in [(.503, 'turquoise'), (.94, 'madder')]:
                    k.box((x, s*.307, z), (.084, .061, .046), mat)
            else:
                for n in range(4):
                    k.box((sign*.444, s*.288, .498+n*.142), (.104, .075-.016*(n % 2), .129),
                          order.cap if n % 2 else 'quarry')
    for n in range(5):
        k.box((0, (n-2)*.185, .027), (.728, .175, .026), 'quarry' if n % 2 else 'stone')


def arcade(k, order):
    """Independent voussoirs with a shallower spandrel filling the extrados."""
    key = order.parapet
    head = 1.49

    def course(profile, depth, tone):
        k.extrude([(x, depth*.5, z) for x, z in profile], (0, -depth, 0), tone)

    if key in ('step', 'clamp', 'tile'):
        # Corbelled passage: diminishing overhangs, then one solid head stone.
        if key == 'step':
            for i in range(3):
                inside = .347-.045*i
                for sign in (-1, 1):
                    k.box(((.50+inside)*.5*sign, 0, 1.13+i*.08), (.5-inside, .61+i*.009, .08),
                          order.cap if i != 1 else order.string)
        else:
            for sign in (-1, 1):
                profile = [(.377, 1.09), (.5, 1.09), (.5, 1.33), (.206, 1.33)]
                course([(sign*x, z) for x, z in profile[::sign]], .616, order.wall)
                for s in (-1, 1):
                    k.beam((.397*sign, .319*s, 1.097), (.182*sign, .319*s, 1.343),
                           .071, .068, order.string)
        k.box((0, 0, 1.41), (1., .603, .16), order.wall)
        for s in (-1, 1):
            k.box((0, .309*s, 1.342), (.997, .052, .063), order.string)
            k.box((0, .309*s, 1.47), (.993, .039, .04), order.accent)
        return head

    pointed = key == 'saw'
    n = 12 if pointed else 11

    def arc(i, outside):
        a = pi*(i/n-1.)
        v = -sin(a)
        h = (.316 if pointed else .277)+.069*outside
        curve = .62*v+.38*(1-abs(cos(a))) if pointed else v
        return (.371+.085*outside)*cos(a), 1.09+h*curve

    for i in range(n):
        u, v, a, b = arc(i, 0), arc(i+1, 0), arc(i, 1), arc(i+1, 1)
        course([u, v, b, a], .677 if i == n//2 else .636+.012*(i % 2),
               order.cap if i % 2 == 0 else order.string)
        course([a, b, (b[0], head), (a[0], head)], .568, order.wall)
    for s in (-1, 1):
        k.box((s*.478, 0, 1.29), (.044, .568, .4), order.wall)
    return head


def gallery(k, style, order, head):
    key = order.parapet
    z = head+.066
    if key in ('pine', 'tile'):
        post = 'tar' if key == 'pine' else 'oxblood'
        k.box((0, 0, head+.042), (1., .696, .084), post)
        k.box((0, 0, head+.09), (.991, .71, .025), order.cap)
        for s in (-1, 1):
            for x in (-.4, -.123, .123, .4):
                k.box((x, s*.25, head+.166), (.057, .061, .166), post)
                k.box((x, s*.26, head+.223), (.122, .114, .054), 'cut')
            k.box((0, s*.276, head+.231), (.91, .088, .047), post)
        if key == 'tile':
            k.roof((0, 0, head+.247), .947, .782, .17, 'slate', 'jade', hip=.121, sweep=.054)
        else:
            k.roof((0, 0, head+.244), .912, .713, .328, 'moss_tile', 'tar', axis='y')
            for s in (-1, 1):
                for side in (-1, 1):
                    # Lap one bar in front of its mate at the peak.
                    y = s*(.365+side*.016)
                    k.beam((side*.382, y, head+.275), (-side*.093, y, head+.651),
                           .048, .05, 'cut')
    elif key == 'clamp':
        k.box((0, 0, head+.03), (1., .697, .06), order.foot)
        for x in (-.38, 0., .38):
            k.box((x, 0, z+.056), (.118, .522, .165), order.wall)
            k.box((x, 0, z+.069), (.046, .57, .141), 'iron')
        k.roof((0, 0, z+.142), .94, .724, .156, 'coal', 'copper', hip=.16)
    elif key == 'step':
        k.box((0, 0, head+.036), (1., .731, .072), order.cap)
        slope(k, z, z+.105, .715, .539, order.string, w=.958, top=.834)
        k.box((0, 0, z+.119), (.872, .562, .039), order.accent)
        for x in (-.337, .337):
            k.box((x, 0, z+.163), (.163, .504, .066), order.cap)
        k.box((0, 0, z+.204), (.302, .422, .141), order.cap)
        k.box((0, 0, z+.276), (.349, .477, .046), order.string)
    else:
        walk(k, order, z, .702)
        for s in (-1, 1):
            crown(k, order, s, z)
    for s in (-1, 1):
        k.box((0, s*.34, head+.034), (.262, .101, .218), order.foot)
        seal(k, style, s, .391, head+.044, .104)


def passage(k, style, order):
    jambs(k, order)
    head = arcade(k, order)
    gallery(k, style, order, head)
