"""Crofts: three different swathes of grain on the same 3 × 3 plot.
Keep the old clipped grain atlas. Geometry describes patches of pressure
and a few real stalk bundles; there are no individual blade meshes.
"""
from math import cos, sin
from random import Random

from ford_botany import card
from ford_granary_goods import barley


def build(k, kind):
    rng=Random(836+177*kind)
    r=rng.uniform
    k.harvest=[]
    # The sheltered end of the field has bent over in the rain. A second,
    # faster wave crosses the furrows, lifting the pale heads unevenly.
    phase=(1.72,2.75,-.64)[kind]
    drift=(.115,-.086,.094)[kind]
    start=(.33,-.57,-.16)[kind]
    for i in range(11):
        u=(i-5)/5.
        near=-1.31+.24*abs(u)**3+.091*cos(3.6*u+phase)+r(-.072,.086)
        far=1.31-.203*abs(u)**4+.066*sin(5.2*u+phase)+r(-.034,.053)
        if kind==2:
            near+=.33*(1.-abs(u+.28))+.193
        if kind==0 and i>7:
            near+=.276
        if kind==1 and i<3:
            near+=.235
        def bed(t,side=0.,z=.027):
            v=near+(far-near)*t
            offset=drift*sin(2.04*v+start+.36*u)
            ridge=(.058 if i>5 else -.031) if kind==1 else .0
            return 1.203*u+offset+ridge+side,v,z
        # Short strips of tilled earth show only through the grain, not a
        # floating district-sized brown square around the crop.
        for j in range(5):
            a,b=j/5.,(j+1)/5.
            k.panel([bed(a,-.102),bed(a,.102),bed(b,.102),bed(b,-.102)],'loam')
        rows=round(5.91*(far-near))
        for j in range(rows):
            f=(j+r(.17,.84))/rows
            x,y,_=bed(f,r(-.046,.044))
            swale=sin(2.43*y+.84*x+phase)*.62+.38*cos(4.36*x-1.3*y)
            rim=max(abs(x),abs(y))
            weight=min(1.,.52+(1.36-rim)*1.84)
            if (i in (0,10) or j in (0,rows-1)) and rng.random()<.19:
                continue
            ripe=(.61,.572,.515)[kind]
            high=(ripe+.134*swale+r(-.076,.037))*weight
            bend=drift*(.63-.56*swale)
            angle=r(-1.57,1.57)
            for a in (angle,angle-1.57 if angle>.0 else angle+1.57):
                green=(.5+.5*swale)*(.16,.53,.24)[kind]
                k.harvest.append((len(k.verts),[.97-green,.86+.17*green,.68+.17*green]))
                card(k,(x,y,.0),r(.373,.489),high,a,rng.randrange(4),bend,r(.81,.99))
    # Woven marker tied at the threshing corner, never six identical
    # upright bundles along each front. Stakes and laid straw sit on soil.
    sign=-1 if kind==1 else 1
    x=sign*.94 if kind!=2 else -.38
    k.beam((x,-1.12,0.),(x+.039*sign,-1.14,.593),.036,.038,'oak')
    k.beam((x,-1.116,.544),(x-.27*sign,-1.116,.526),.022,.021,'cut')
    cloth=[(x,-1.13,.543),(x-.22*sign,-1.124,.529),
           (x-.206*sign,-1.17,.36),(x-.081*sign,-1.18,.376),(x,-1.153,.331)]
    k.panel(cloth,'team')
    k.panel(cloth[::-1],'team')
    if kind==2:
        for u,v,h in [(-.1,-1.021,.452),(.105,-1.146,.419),(.198,-.92,.496)]:
            barley(k,u,v,.017,.13,h)
        for j in range(17):
            x=r(-.88,.475)
            y=r(-1.25,-.862)
            k.beam((x,y,.025),(x+.184,y+r(-.065,.074),r(.04,.074)),.018,.024,'reed')
    # Spontaneous flowers only at the ends of furrows.
    for j in range(14):
        s=1 if j%4<2 else -1
        a,b=r(.78,1.248)*s,r(.89,1.27)*(-1 if j%2 else 1)
        if kind==2 and b<0 and a<0:
            continue
        h=r(.211,.397)
        for angle in (-.72,.863):
            card(k,(a,b,.009),.371,h,angle,(4,7,6,4,7)[j%5],.031,r(.67,.91))
    # Give the canopy a natural edge while keeping the entire crop (including
    # translucent corners of leaves) inside the building collision envelope.
    x,y,z=zip(*k.verts)
    dx,dy=(max(x)+min(x))*.5,(max(y)+min(y))*.5
    sx,sy=2.964/(max(x)-min(x)),2.964/(max(y)-min(y))
    k.verts=[((a-dx)*sx,(b-dy)*sy,c) for a,b,c in k.verts]
