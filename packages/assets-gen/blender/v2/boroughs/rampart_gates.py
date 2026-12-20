"""One true passage per gate bay. No painted tunnel, stretched keystone or
loose bars across the path. The client repeats rigid bays for long gates.
"""
from math import cos, sin, pi
from rampart_stone import crown, seal, slope, walk
from rampart_eaves import hide, hipped
from rampart_bond import block, voussoir
from picket_joinery import leaf, pin, timber


def jambs(k, order):
    key = order.parapet
    for sign in (-1, 1):
        x = sign*.451
        # The broad end walls of a single gate are as visible as its arch.
        # Heavy springing, through stones, and the battered courses beneath.
        def course(inner, lo, hi, base, cap, mat, joint=None):
            left,right = sorted((sign*inner, sign*.5))
            if joint is None:
                block(k,left,right,lo,hi,base,cap,mat,wear=.011,seated=True)
            else:
                # Alternate through stones with a pair of deep stretchers.
                for a,b in ((-.5*base,joint),(joint,.5*base)):
                    block(k,left,right,lo,hi,b-a,b-a+.5*(cap-base),mat,
                          y=.5*(a+b),wear=.009,seated=True)
        course(.366,.022,.196,.721,.721,order.foot)
        course(.374,.196,.378,.701,.602,order.wall)
        course(.37,.378,.424,.653,.653,order.string)
        course(.402,.424,.567,.574,.574,order.wall,-.095)
        course(.402,.567,.678,.589,.569,order.wall)
        course(.402,.678,.856,.574,.584,order.wall)
        course(.402,.856,.998,.584,.574,order.wall,.076)
        course(.364,.998,1.09,.661,.675,order.cap)
        for s in (-1, 1):
            leaf(k,sign,.041*s,.254*s,.078,.941,.391,'iron','gold')
            # The pilaster rises from the battered shoe into a spring block.
            if key in ('saw', 'schist'):
                k.drum((x, s*.302, .418), .048, .041, .591, 8, order.cap)
                for z in (.454, .964):
                    k.drum((x, s*.302, z), .048, .048, .03, 8, order.accent)
            elif key in ('pine', 'tile', 'clamp', 'hide'):
                post = 'tar' if key in ('pine', 'hide') else 'iron' if key == 'clamp' else 'oxblood'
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
                    left,right = sorted((sign*.387,sign*.496))
                    z = .423+n*.144
                    d = .087-.012*(n%2)
                    block(k,left,right,z,z+.145,d,d-.004,
                          order.cap if n % 2 else 'quarry',y=.29*s,wear=.008)
    # Two well-worn tracks interrupted by a few through pavers.
    for n in range(5):
        y=(n-2)*.184
        joint=.076 if n%2 else -.148
        for u,v in ((-.363,joint), (joint,.363)):
            block(k,u,v,.017,.04,.181,.176,'quarry' if n==2 and u<0 else 'stone',y=y,wear=.005,seated=True)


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
                    a,b=sorted((sign*inside,sign*.5))
                    block(k,a,b,1.09+i*.08,1.17+i*.08,.635+i*.008,.611+i*.012,
                          order.cap if i!=1 else order.string,seated=True)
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
        keystone = abs((i+.5)-n*.5) < .65
        voussoir(k,[u,v,b,a],.719 if keystone else .65+.012*(i%2),
                 order.cap if keystone or i%2==0 else order.string,.008)
        course([a, b, (b[0], head), (a[0], head)], .568, order.wall)
    for s in (-1, 1):
        k.box((s*.478, 0, 1.29), (.044, .568, .4), order.wall)
    return head


def gallery(k, style, order, head):
    key = order.parapet
    z = head+.066
    if key == 'hide':
        hide(k, head)
    elif key in ('pine', 'tile'):
        post = 'tar' if key == 'pine' else 'oxblood'
        k.box((0, 0, head+.042), (1., .696, .084), post)
        k.box((0, 0, head+.09), (.991, .71, .025), order.cap)
        for s in (-1, 1):
            for x in (-.4, -.123, .123, .4):
                k.box((x, s*.25, head+.166), (.057, .061, .166), post)
                k.box((x, s*.26, head+.223), (.122, .114, .054), 'cut')
            timber(k,(-.462,s*.276,head+.231),(.462,s*.276,head+.231),.091,.047,post)
            for x in (-.277,0.,.277):
                for lean in (-1,1):
                    k.beam((x,s*.288,head+.201),(x+lean*.083,s*.278,head+.119),
                           .021,.027,post)
        if key == 'tile':
            hipped(k, head+.247)
            # The upturned outer corners sit higher than the centre. Carry
            # each rafter out to its own point under the curved drip edge.
            for s in (-1,1):
                for x in (-.4,-.123,.123,.4):
                    height=head+.226+.054*(x/.4735)**2
                    timber(k,(x,s*.246,head+.221),(x,s*.381,height),.071,.052,post)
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
        hipped(k, z+.142, steel=True)
        for x in (-.38,0.,.38):
            timber(k,(x,-.35,z+.118),(x,.35,z+.118),.084,.043,'iron')
        for s in (-1,1):
            for x in (-.382,0.,.382):
                pin(k,(x,.284*s,z+.073),s,.019,.023,'gold')
    elif key == 'step':
        k.box((0, 0, head+.036), (1., .731, .072), order.cap)
        slope(k, z, z+.105, .715, .539, order.string, w=.958, top=.834)
        k.box((0, 0, z+.119), (.872, .562, .039), order.accent)
        for x in (-.337, .337):
            k.box((x, 0, z+.163), (.163, .504, .066), order.cap)
        # A perforated roof comb instead of yet another stacked plinth.
        for i in (-1,0,1):
            block(k,.124*i-.038,.124*i+.038,z+.131,z+.282,.267,.231,
                  order.cap,wear=.007)
        block(k,-.209,.209,z+.277,z+.331,.322,.271,order.string)
        for s in (-1,1):
            k.box((0.,s*.162,z+.307),(.094,.013,.058),order.accent)
    else:
        walk(k, order, z, .702)
        for s in (-1, 1):
            crown(k, order, s, z, gate=True)
    for s in (-1, 1):
        k.box((0, s*.34, head+.034), (.262, .101, .218), order.foot)
        seal(k, style, s, .391, head+.044, .084)


def passage(k, style, order):
    jambs(k, order)
    head = arcade(k, order)
    gallery(k, style, order, head)
