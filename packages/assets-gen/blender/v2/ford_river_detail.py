"""Small-scale weathering and the work of the river; all heights in local tiles."""
from math import cos, sin, tau
from random import Random

from ford_botany import card
from ford_river_kit import lathe


def ivy(k,p,q,spread,flower=7,seed=83):
    """One hanging runner and scattered tufts along its outer silhouette."""
    rng=Random(seed)
    for j in range(12):
        t=j/11
        x,y,h=(a+(b-a)*t for a,b in zip(p,q))
        r=spread*(.64+.45*cos(6*t)**2-.23*t)
        x+=spread*(.29*sin(7*t)+rng.uniform(-.21,.21))
        card(k,(x,y-.033,h-r*.5),r*1.42,r*1.3,rng.uniform(-.41,.44),4,
             lean=-.22*r,tone=rng.uniform(.79,1.05))
        if j in (1,4,7,8,10):
            card(k,(x+.155*r,y-.069,h-.38*r),r*1.11,r*1.18,.11,
                 flower if j!=7 else 4,lean=.09*r)


def kiln(k,first=False):
    if first:
        k.box((.846,.496,2.256),(.18,.169,.121),'tar')
        k.box((.846,.496,2.319),(.222,.205,.051),'oxblood')
        k.box((.846,.496,2.355),(.128,.136,.022),'shade')
        return
    x,y=-.962,.561
    for j in range(8):
        h=2.457+.089*j
        k.box((x,y,h),(.323-.009*(j%3),.319-.006*(j%2),.088),
              ('stone','lime','chalk','stone')[j%4])
    for i in (-1,1):
        k.box((x+i*.171,y-.105,2.536),(.068,.114,.31),'stone')
    for h,b,d,m in ((3.139,.351,.071,'stone'),(3.193,.381,.044,'chalk'),
                    (3.226,.316,.033,'tar')):
        k.box((x,y,h),(b,b,d),m)
    for u in (-1.045,-.888):
        lathe(k,u,y,3.235,[(.059,0),(.053,.088),(.071,.091),(.072,.137),(.041,.139),(.033,.103)],
              ('clay','cut','oxblood','clay','shade'),8)
        k.box((u,y,3.307),(.072,.072,.063),'shade')


def grain_mark(k):
    """Hanging guild board: a wheat ear on oxblood, no lettering."""
    x,y,z=1.459,-1.47,.975
    k.beam((x,-.677,1.297),(x,-1.594,1.297),.079,.08,'tar')
    k.beam((x,-.7,1.013),(x,-1.185,1.292),.048,.055,'cut')
    for side in (-1,1):
        u=x+.102*side
        k.beam((x,y,1.29),(u,y,1.117),.019,.019,'tar')
    def plaque(radius,v):
        return [(x+radius*cos(i*tau/8+tau/16),y+v,z+radius*sin(i*tau/8+tau/16))
                for i in range(8)]
    k.extrude(plaque(.224,.039),(0,-.078,0),'cut')
    k.extrude(plaque(.193,.041),(0,-.087,0),'oxblood')
    k.beam((x,y-.054,z-.145),(x,y-.054,z+.131),.014,.018,'gold')
    for side in (-1,1):
        for i in range(4):
            h=z-.091+.048*i
            k.beam((x,y-.055,h),(x+side*(.092-.009*i),y-.055,h+.06),.021,.024,'straw')


def mill_finish(k,old):
    kiln(k)
    # Cold stone footing: raised and recessed courses cut around the mill door.
    for j in range(4):
        for i in range(5):
            x=-1.196+i*.314+.083*(j%2)
            k.box((x,-.618-.011*sin(x+j),.095+.193*j),(.302,.076,.183),
                  ('stone','stone','lime','stone','chalk')[(2*i+j)%5])
        k.box((1.287,-.611,.095+.193*j),(.268,.079,.181),'stone' if j%2 else 'lime')
    for side in (-1,1):
        x=.046+side*1.531
        for j in range(4):
            for i in range(4):
                k.box((x,-.302+i*.362+.076*(j%2),.098+.191*j),(.091,.349,.182),
                      'lime' if (j+i)%3==0 else 'stone')
        for u in (-.344,.867):
            k.box((x,u,1.329),(.104,.269,.365),'shade')
            for t in (-.138,0,.138):
                k.box((x,u+t,1.332),(.137,.024,.398),'cut')
            k.box((x,u,1.13),(.221,.407,.052),'oak')
    for x in (-1.444,-.751,.253,1.574):
        k.beam((x,-.646,1.394),(x,-.891,1.71),.066,.079,'oxblood')
        k.box((x,-.752,1.707),(.091,.44,.075),'cut')
    for h in (.344,.808):
        k.box((.702,-.783,h),(.207,.025,.043),'tar')
    k.box((1.061,-.801,.52),(.048,.056,.062),'gold')
    ivy(k,(-1.258,-.874,1.869),(-1.642,-.766,.067),.37)
    ivy(k,(-1.668,-.766,1.806),(-1.578,-.861,1.22),.305,4,15)
    ivy(k,(1.542,-.784,1.764),(1.686,-.706,.472),.292,6,4)
    if not old:
        grain_mark(k)
        ivy(k,(1.016,-.663,2.44),(.998,-.739,2.008),.242,7,7)
        for i in range(4):
            k.beam((.422+.379*i,-1.443,1.484),(.422+.379*i,-.641,1.714),.044,.106,'oak')
        k.box((.616,-.646,2.009),(.531,.156,.103),'oxblood')
        for i in range(4):
            card(k,(.4+.133*i,-.706,2.006),.283,.224,.015,6 if i%3 else 4)
