"""Aegis • the penannular court of the Bell and the Cross.

Two drum towers frame the gate; a flat-topped keep, paired stair spires
and an oriel occupy the rear ridge. The south and west walls stay low
enough to see into the bailey from the match camera.
"""
from math import cos, sin, tau
from bastion_standards import standard
from citadel_crowns import ironwork, pennant, way
from keep_stone import courses, loopholes, oblong, port, rake, roundel


def hood(k, x, y, z, r, height, n=10):
    """Slate skirts flare out at the cornice, with copper lead rolls at the hips."""
    ring = roundel(x, y, n)
    prev = ring(r*.97, z)
    k.panel(prev[::-1], 'tar')
    for level, width, mat in ((.077, 1., 'cut'), (.244, .701, 'slate'),
                              (.523, .439, 'slate'), (.947, .083, 'slate')):
        upper = ring(r*width, z+height*level)
        k.join(prev, upper, mat)
        if mat == 'slate':
            def roll(points, i, t):
                a, b = points[i], points[(i+1)%n]
                u, v, w = (p+t*(q-p) for p, q in zip(a,b))
                return u, v, w+.012
            for j in range(n):
                k.panel([roll(prev,j,0.), roll(prev,j,.069),
                         roll(upper,j,.069), roll(upper,j,0.)], 'copper')
        prev = upper
    k.drum((x, y, z+height*.911), .058, .048, .089, 8, 'gold')
    k.drum((x, y, z+height*.911+.087), .047, .009, .129, 8, 'gold')


def parapet(k, ring, r, z, thick, height, width):
    """Low solid sill, black timber fighting deck, gaps between capped stones."""
    courses(k, ring, [(z, r, None), (z+height, r, 'stone'),
                      (z+height, r-thick, 'quarry'), (z, r-thick, 'stone')])
    # Keep a continuous rim behind the centreline of the merlons.
    for i, a in enumerate(ring(r, z)):
        b = ring(r, z)[i-1]
        w = ((a[0]-b[0])**2+(a[1]-b[1])**2)**.5
        if w < .196:
            continue
        n = max(1, round(w/width))
        ux, uy = (a[0]-b[0])/w, (a[1]-b[1])/w
        t = w/n
        def p(x, d, h):
            return b[0]+ux*x-uy*d, b[1]+uy*x+ux*d, z+h+height
        for j in range(n):
            u = (j+.5)*t
            for h, lift, d, mat in ((0., .203, 0., 'quarry'), (.203, .053, .014, 'chalk')):
                k.extrude([p(u+t*s*.291+s*d,v,h) for s,v in
                           ((-1,-d),(1,-d),(1,thick+d),(-1,thick+d))],
                          (0., 0., lift), mat)


def drum_tower(k, x, y, r, level, turret=False):
    # Splayed foot, two staggered tiers of loops and a projecting corbel table.
    drum = roundel(x, y, 12)
    courses(k, drum, [(.028, r+.106, None), (.212, r+.081, 'stone'),
                      (.561, r, 'stone'), (.577, r+.027, 'sill'),
                      (.658, r+.027, 'quarry'), (.661, r, 'stone')])
    loops = [1,0]*6
    loopholes(k, drum, r, .661, level-.35, loops, .101, .287, 'stone')
    courses(k, drum, [(level-.35, r, None), (level-.212, r, 'stone'),
                      (level-.121, r+.081, 'quarry'), (level-.043, r+.08, 'stone'),
                      (level, r+.09, 'chalk')], top=True)
    for idx in range(12):
        a = (idx+.49)*tau/12
        point = (x+r*sin(a), y-r*cos(a), level-.267)
        k.beam(point, (x+(r+.058)*sin(a), y-(r+.058)*cos(a), level-.099),
               .088, .088, 'sill')
    if turret:
        courses(k, drum, [(level, r+.008, None), (level+.272, r+.008, 'tar'),
                          (level+.325, r+.046, 'cut')])
        for i in range(8):
            a = i*tau/8
            k.box((x+r*cos(a), y+r*sin(a), level+.203), (.064,.069,.428), 'oak')
        hood(k, x, y, level+.354, r+.15, .725)
    else:
        parapet(k, drum, r+.082, level, .127, .209, .46)


def wall(k, a, b, length, z, along_x=True):
    """Curtain with a stepped exterior and a clear rear chemin de ronde."""
    n = round(length/.44)
    # The local x axis goes from the first to the last tower.
    start = len(k.verts)
    wall = oblong(0., 0., length*.5, .181, .045)
    courses(k,wall,[(.025,.095,None),(.138,.087,'stone'),(.534,.007,'stone'),
                    (.557,.029,'quarry'),(.622,.029,'quarry'),(.621,0.,'sill')])
    count = max(1, round(length/.72))
    outer = (b>0 if along_x else a<0)
    loops = [0]*8
    loops[4 if outer else 0] = count
    loopholes(k, wall, 0., .621, z-.116, loops, .096, .238, 'stone')
    courses(k,wall,[(z-.116,0.,None),(z-.051,.037,'stone'),(z,.037,'quarry')],top=True)
    for s in (-1,1):
        k.box((0.,s*.166,z+.061),(length,.131,.123),'stone')
        # Leave the inner edge at knee height, along a timber boardwalk.
        if s == (1 if outer else -1):
            for j in range(n):
                if not along_x and j == 0:
                    continue  # let the low hipped sentry roof close this end
                x = length*((j+.5)/n-.5)
                k.box((x,s*.162,z+.235),(length*.536/n,.161,.242),'quarry')
                k.box((x,s*.162,z+.361),(length*.587/n,.186,.046),'chalk')
    for j in range(1,round(length/.86)):
        x=length*(j/round(length/.86)-.5)
        s = 1 if outer else -1
        k.box((x,s*.205,.243),(.186,.276,.427),'quarry')
        k.beam((x,s*.256,.407),(x,s*.187,z-.11),.144,.176,'stone')
        k.box((x,s*.227,z-.193),(.178,.159,.099),'sill')
    for j in range(start,len(k.verts)):
        x,y,h = k.verts[j]
        k.verts[j] = (x+a,y+b,h) if along_x else (a-y,b+x,h)


def gate(k):
    for s in (-1,1):
        drum_tower(k, s*1.031, -1.671, .528, 1.957)
        standard(k,'west_europe',(s*1.031,-2.329,1.823),.427,.844)
        wall(k, 1.595*s,-1.615,.804,1.123)
    deck = ironwork(k,0.,-1.979,.052,.452,.829,.404,.156,.629,
                    'stone','quarry',pointed=True,raised=.392)
    way(k,0.,-2.478,.926,1.21)
    for s in (-1,1):
        k.beam((s*.429,-2.431,.123),(s*.526,-2.065,1.065),.021,.021,'iron')
    k.box((0.,-1.686,deck+.078),(1.287,.747,.156),'stone')
    for i in (-1,0,1):
        k.box((.381*i,-1.952,deck+.259),(.24,.154,.212),'quarry')
        k.box((.381*i,-1.952,deck+.384),(.276,.181,.041),'chalk')
    k.box((0.,-2.121,1.391),(.323,.117,.332),'oxblood')
    k.box((0.,-2.197,1.391),(.196,.037,.053),'gold')
    k.box((0.,-2.196,1.391),(.057,.037,.25),'gold')


def great_tower(k):
    x, y = -.128, .704
    shell = oblong(x,y,1.001,.882,.108)
    courses(k,shell,[(.029,.158,None),(.379,.131,'stone'),(.947,.007,'stone'),
                     (1.06,.016,'quarry'),(1.107,0.,'sill')])
    faces=[4,0,3,0,4,0,3,0]
    loopholes(k,shell,0.,1.107,2.043,faces,.123,.382,'stone')
    courses(k,shell,[(2.043,0.,None),(2.124,.061,'quarry'),(2.183,.069,'chalk'),
                     (2.241,0.,'sill')])
    loopholes(k,shell,0.,2.241,3.524,faces,.18,.503,'stone')
    courses(k,shell,[(3.524,0.,None),(3.574,.063,'quarry'),(3.867,.073,'stone'),
                     (3.955,.201,'quarry'),(4.071,.201,'stone'),(4.133,.219,'chalk')],top=True)
    # Corbel table and low machicolations look like a continuous carved belt
    # from the game camera; leave the dark drops open between the brackets.
    for i in range(4):
        for n in range(-3,4):
            at = n*(.279 if not i%2 else .243)
            def p(d,h):
                return ((x+at,y-.882-d,h),(x+1.001+d,y+at,h),
                        (x-at,y+.882+d,h),(x-1.001-d,y-at,h))[i]
            k.beam(p(.049,3.662),p(.162,3.93),.108,.153,'quarry')
            k.box(p(.143,3.865),(.157,.164,.122),'chalk')
    parapet(k,shell,.213,4.133,.177,.206,.388)
    k.box((x,y,4.152),(1.972,1.771,.044),'oak')
    k.box((x,y+.207,4.218),(.612,.458,.122),'tar')
    k.roof((x,y+.207,4.271),.733,.628,.281,'slate','cut',hip=.144)
    pennant(k,(-.688,.685,4.156),.939,1.118,.414)
    # A taller spire on the far stair; the west stair stops a floor sooner.
    for u,v,r,h in ((1.004,1.486,.353,4.37),(-1.171,-.198,.285,2.697)):
        wall_ring = roundel(u,v,10)
        courses(k,wall_ring,[(.023,r+.093,None),(.429,r+.062,'stone'),
                             (.672,r,'quarry'),(1.207,r,'stone')])
        for j in range(2):
            base = 1.207+(h-1.207)*j*.5
            loopholes(k,wall_ring,r,base,base+(h-1.207)*.5,[1,0]*5,.083,.244,'quarry')
        courses(k,wall_ring,[(h,r,None),(h+.114,r+.059,'stone'),(h+.212,r+.064,'chalk')])
        hood(k,u,v,h+.212,r+.146,.898 if h>4 else .643)
    standard(k,'west_europe',(-.136,-.292,3.466),.707,1.156)
    standard(k,'west_europe',(-1.232,.775,3.465),.664,1.139,(0.,-1.))
    standard(k,'west_europe',(.996,.514,3.466),.629,1.117,(0.,1.))
    port(k,.104,-.274,.251,.549,.552,.209,'quarry','chalk')
    rake(k,.104,-.883,.574,.613,.231)


def donjon(k):
    for s in (-1,1):
        wall(k,s*2.004,.053,3.551,1.388,False)
    wall(k,0.,1.936,4.122,1.583)
    drum_tower(k,-1.874,1.867,.429,2.164,True)
    drum_tower(k,1.914,1.905,.416,2.134)
    gate(k)
    great_tower(k)
    # Lower square returns retain a sheltered sentry slope below the gate drums.
    for s in (-1,1):
        outer = oblong(s*2.018,-1.583,.293,.288,.066)
        courses(k,outer,[(.021,.117,None),(.187,.117,'sill'),(.615,.0,'stone'),
                         (.679,.0,'quarry')])
        loopholes(k,outer,0.,.679,1.337,[1,0,1,0,1,0,1,0],.095,.257,'stone')
        courses(k,outer,[(1.337,.0,None),(1.433,.051,'quarry'),(1.529,.055,'oak')])
        k.roof((s*2.018,-1.583,1.519),.778,.782,.368,'slate','tar',hip=.259)
    # Stair to the inner walk in the re-entrant of the eastern wall.
    rake(k,1.537,-.984,.345,1.368,1.366,11,'oak','cut')
    k.box((1.533,.544,1.368),(.721,.349,.092),'oak')
    for x in (1.307,1.721):
        k.box((x,.497,.728),(.103,.097,1.376),'tar')
    # A short inward lean-to shelters stores against the western wall.
    for n in range(4):
        y=-.906+n*.507
        k.box((-1.388,y,.581),(.072,.072,1.112),'tar')
        k.beam((-1.392,y,.746),(-1.617,y,1.194),.061,.072,'oak')
        if n<3:
            k.crate(-1.613,y+.212,.044,.307,.331,.262)
    k.roof((-1.601,-.135,1.108),.624,1.918,.344,'slate','oak',axis='y')
