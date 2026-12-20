"""Wind gate: the four pale sails, not a tall spire, mark the end of town."""
from math import cos, sin, tau

from aegis_dyers_craft import arc_door, window
from ford_river_kit import lathe, sheaf
from ford_spur_wood import banner

HUB = 2.405
FRONT = .861


def rim(k, sides, r, z, w, material):
    for i in range(sides):
        k.beam(at(i,sides,r,z),at(i+1,sides,r,z),w,w,material)


def at(i,sides,r,z):
    return r*sin(tau*i/sides),-r*cos(tau*i/sides),z


def base(k):
    # Twin courses project below the drum. Individual quoins have
    # unequal widths and lean inwards with the taper in the shaft.
    lathe(k,0,0,0,[(.868,0),(.862,.081),(.767,.106),(.758,.264),
        (.695,.32),(.58,.94),(.53,1.28),(.443,1.89)],
        ['sill','stone','stone','quarry','lime','lime','plaster'],12)
    for i in range(8):
        a,b=i+.5,i+.51
        k.beam(at(a,8,.746,.084),at(b,8,.554,.978),.143,.151,
               'stone' if i%3 else 'quarry',True)
        k.beam(at(a,8,.756,.288),at(b,8,.747,.356),.177,.149,'quarry')
        k.beam(at(b,8,.576,.837),at(b,8,.553,.894),.156,.154,'fossil')
    k.box((0,-.708,.483),(.552,.233,.763),'sill')
    k.box((0,-.827,.065),(.613,.321,.13),'quarry')
    arc_door(k,0,-.822,.122,.392,.679)
    for x in (-1,1):
        k.box((x*.638,0,.584),(.113,.248,.376),'quarry')
        window(k,x*.692,0,.598,.196,.287,True if x>0 else 'left')
    # Grain waits for the upper door; no piles in the walking lane.
    for j,(x,y,s) in enumerate([(-.563,-.693,.89),(-.779,-.519,.79),
                                 (-.793,-.768,.86),(.724,.596,.94),(.579,.792,.71)]):
        sheaf(k,x,y,.053,s,'linen' if j%2 else 'sand')


def staging(k):
    # Projecting working gallery. Omit the rail across the loading bay.
    lathe(k,0,0,0,[(.58,.991),(.88,.988),(.892,1.055),(.53,1.062)],
          ['tar','cut','oak'],12)
    for i in range(12):
        k.beam(at(i,12,.601,.685),at(i,12,.881,1.016),.057,.065,'oak')
        k.beam(at(i,12,.876,1.008),at(i,12,.877,1.286),.043,.042,'tar')
        if i not in (2,3):
            for z,w,m in [(1.278,.049,'cut'),(1.152,.027,'oak')]:
                k.beam(at(i,12,.875,z),at(i+1,12,.875,z),w,w,m)
    for n,side in enumerate([True,'left']):
        window(k,.484 if n==0 else -.484,0,1.486,.211,.323,side,shutters=True)
    window(k,0,.486,1.481,.223,.333,'back',shutters=True)
    # Millers hoist the sacks in through an open bay behind the sail.
    k.box((0,-.487,1.361),(.318,.112,.595),'oak')
    k.box((0,-.536,1.366),(.246,.026,.563),'tar')
    k.beam((0,-.378,1.737),(0,-.78,1.737),.064,.082,'oak')
    k.box((0,-.721,1.477),(.019,.022,.474),'cut')
    sheaf(k,0,-.701,1.074,.621,'linen')
    banner(k,.62,-.627,1.251,.205,.391,tau/8)
    banner(k,-.622,.627,1.251,.205,.391,tau*5/8)


def cap(k):
    # A shallow corbelled, timber-faced turning head, kept clear of the
    # moving stocks. The roof has a curved kick and four copper hips.
    lathe(k,0,0,0,[(.444,1.737),(.553,1.837),(.552,1.889),
        (.499,1.896),(.496,2.308),(.507,2.376),(.657,2.393),
        (.663,2.44),(.508,2.495),(.317,2.776),(.106,2.911),(.016,2.932)],
        ['oak','tar','cut','oxblood','tar','oak','cut','moss_tile','slate',
         'copper','gold'],12)
    for i in range(12):
        k.beam(at(i,12,.419,1.596),at(i,12,.554,1.846),.048,.057,'oak')
        k.beam(at(i,12,.493,1.902),at(i,12,.497,2.375),.066,.056,'cut')
        k.beam(at(i,12,.49,2.062),at(i+1,12,.49,2.31),.048,.048,'oak')
        if i%3==0:
            for (r,z),(s,w) in zip([(.66,2.446),(.509,2.505),(.326,2.779)],
                                   [(.509,2.505),(.326,2.779),(.095,2.929)]):
                k.beam(at(i,12,r,z),at(i,12,s,w),.043,.038,'cut')
    rim(k,12,.503,1.933,.039,'cut')
    k.box((0,0,2.956),(.055,.056,.157),'oak')
    k.box((0,0,3.031),(.077,.077,.062),'gold')
    k.beam((0,-.26,HUB),(0,-.835,HUB),.144,.139,'tar',True)
    k.beam((0,-.694,HUB),(0,-.764,HUB),.165,.158,'gold',True)


def rotor(k):
    split=len(k.verts)
    k.beam((0,-.796,HUB),(0,-.958,HUB),.202,.191,'oak',True)
    k.beam((0,-.952,HUB),(0,-.987,HUB),.105,.109,'gold',True)
    for i in range(4):
        a=tau*(i+.293)/4
        c,s=cos(a),sin(a)

        def p(r,u=0.,front=0.):
            # Width is measured across the spar; tension bows the cloth
            # between the lacing edge and the slender outer batten.
            return s*r+c*u, -FRONT-front-u*.19, HUB+c*r-s*u

        k.beam(p(.051),p(.953),.047,.049,'oak')
        k.beam(p(.134,0,.003),p(.21,0,.003),.067,.062,'tar')
        # A broad linen wing reads at tactical zoom. End the wider web
        # short of the stock so even a corner in mid-turn fits the plot.
        k.beam(p(.244,.232),p(.888,.323),.017,.018,'cut')
        for j in range(8):
            r=.245+.091*j
            w=.232+j*.013
            if j in (0,2,4,6,7):
                k.beam(p(r,-.036,.011),p(r,w+.014,.011),.016,.018,'cut')
            if j==0:
                continue
            def point(index,t):
                y=(.232+index*.013)*t
                return p(.245+.091*index,y,.044*sin(t*3.14159)-.006)
            for t,u in [(0.,.49),(.49,1.)]:
                cloth=[point(j-1,t),point(j-1,u),point(j,u),point(j,t)]
                mat='madder' if j==7 else 'linen'
                k.panel(cloth,mat)
                k.panel(cloth[::-1],mat)

    # streams() centres the whole working envelope at export; carry
    # the same offset to the rotation centre, in glTF coordinates.
    x,y,z=zip(*k.verts)
    k.rotor=(split,(-(max(x)+min(x))*.5,HUB-min(z),FRONT+(max(y)+min(y))*.5))


def build(k):
    base(k)
    staging(k)
    cap(k)
    rotor(k)
