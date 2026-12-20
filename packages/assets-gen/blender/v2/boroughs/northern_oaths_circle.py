"""Rain font in a cleft ring, 2×2. The tall faces and the sword are
turned toward the same open walk; keep the southern arc low or broken."""
from math import cos, pi, sin, tau

from northern_oaths import hearth, shield, slab
from northern_oaths_granite import Stone, fern, ivy, stele

RING=(
    Stone(-.381, .394, .722,.637,.362,1.341, .057,(1.018,.911,.969),'quarry'),
    Stone( .053, .692, .473,.364,.235, .964,-.129,(.943,1.,.904),'sill'),
    Stone(-.718, .041,1.236,.448,.224, .826,-.067,(.924,.97,1.),'sill'),
    Stone( .483, .583,-.417,.413,.239, .642, .134,(.988,1.,.836),'quarry'),
    Stone(-.597,-.454,1.955,.399,.231, .544,-.104,(.897,.90,1.),'quarry'),
    Stone( .743, .108,-1.12,.382,.201, .501,-.193,(1.,.95,.88),'sill'),
    Stone(-.132,-.745, 2.82,.340,.217, .314, .163,(.961,1.,.904),'sill'),
    Stone( .639,-.358,-1.83,.293,.177, .255, .061,(.864,.95,1.),'quarry'),
)


def ring_path(k):
    """Fragments of two concentric stone kerbs and three broad treads."""
    for i in range(17):
        if i in (0,1,7,12,16):
            continue
        a=tau*i/17.-.704
        r=.755+.022*sin(i*3.97)
        slab(k,(r*cos(a),r*sin(a),.021),.264,.293,.069+.037*sin(i*5.3)**2,
             'sill' if i%4 else 'quarry',a+pi*.5,chip=.241)
    for i in range(13):
        if i in (0,3,10):
            continue
        a=tau*i/13.-.747
        r=.401+.018*cos(i*2.76)
        slab(k,(r*cos(a),r*sin(a),.022),.178,.148,.067+.014*sin(i*4.8),
             'sill' if i%3 else 'quarry',a+pi*.5,chip=.167)
    for i in range(3):
        s=.313+.174*i
        slab(k,(s,-s,.019),.421+.049*i,.223,.074-.011*i,'quarry' if i==2 else 'sill',
             .863-.046*i,chip=.21)


def font(k):
    """A hollow stone basin with a narrow lip of verdigris. The glint
    belongs only to the rainwater below that lip."""
    def ring(r,h,rough):
        return [(cos(i*tau/13)*(r+rough*cos(5.4*i)),sin(i*tau/13)*(r+rough*sin(5.3*i)),
                 h+rough*.63*sin(i*7.47)) for i in range(13)]
    a=ring(.315,.029,.012)
    for radius,h,wear,mat in ((.309,.113,.021,'sill'),(.252,.149,.01,'quarry'),
                               (.19,.15,.008,'sill'),(.236,.235,.014,'quarry'),
                               (.25,.26,.004,'sill'),(.231,.28,.004,'copper'),
                               (.197,.28,.002,'quarry'),(.185,.243,0.,'copper')):
        b=ring(radius,h,wear)
        k.join(a,b,mat)
        a=b
    k.panel(a,'pool')


def pledge(k):
    # A broad bladed oath sword set beside the shield, not across the
    # carved face. The ridge of the fuller and the quillons catch the sun.
    def point(u,v,h):
        return (-.173+.727*u+.686*v-.126*h,-.324+.686*u-.727*v-.017*h,h)
    blade=[point(u,d,.012) for u,d in ((-.037,0.),(0.,.012),(.037,0.),(0.,-.013))]
    hilt=[point(u,d,.538) for u,d in ((-.052,0.),(.007,.021),(.052,0.),(0.,-.021))]
    k.join(blade,hilt,'iron')
    for side in (-1,1):
        a,b=point(.037*side,0.,.012),point(.052*side,0.,.534)
        k.beam(a,b,.008,.012,'fossil')
        k.beam(point(0.,0.,.546),point(side*.133,0.,.519),.033,.039,'iron',bevel=True)
    k.beam(point(0.,0.,.55),point(0.,0.,.69),.039,.047,'tar',bevel=True)
    k.drum(point(0.,0.,.67),.04,.028,.05,7,'gold')
    k.drum(point(0.,0.,.54),.037,.038,.047,7,'gold')
    shield(k,(.173,-.216,.221),.193,.676,lean=.341)


def memorial(k):
    ring_path(k)
    for i,stone in enumerate(RING):
        stele(k,stone,i,i if i<3 else None)
    for i,side,height,n in ((0,-1,.72,14),(1,1,.64,10),(2,-1,.34,5),
                            (3,1,.79,8),(4,-1,.48,6)):
        ivy(k,RING[i],side,height,n)
    for x,y,size in ((-.713,.368,.232),(-.372,.201,.131),(-.797,-.242,.204),
                     (.291,.71,.226),(.62,.372,.216),(-.351,-.647,.164),
                     (.814,-.132,.171)):
        fern(k,x,y,size)
    font(k)
    pledge(k)
    for x,y in ((-.438,-.121),(.318,.37)):
        k.drum((x,y,.029),.069,.099,.101,8,'iron')
        k.drum((x,y,.111),.106,.103,.038,8,'copper')
        hearth(k,(x,y,.139),.084)
