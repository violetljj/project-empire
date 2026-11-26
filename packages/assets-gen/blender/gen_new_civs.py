"""Six age-one houses of government and dwellings, based on the TASK-006 design sheet."""
import argparse
import math
import random
import sys
from pathlib import Path

from mathutils import Vector

sys.path.insert(0,str(Path(__file__).resolve().parent))
from architectural_paint import apply_architectural_paint
from building_craft import barrel, doorway, palette
from civ6_details import archrow, banner, face, front_disc, roof, stair
from civ6_paint import Frescoes
from common_utils import add_socket, export_glb, reset_scene
from gen_courts import CourtMesh, brazier, shrub, terrace, tile_base, tube, vase

PIGMENTS={
    "pinewood":"65432e","limestone":"e1c99d","paving":"b6a385","adobe":"bf986f",
    "sand":"d8b688","basalt":"393947","jade":"338882","enamel":"2d9492",
    "cobalt":"51416b","wine":"823c50","lichen":"92a35e","leaf":"6e8253",
    "leaf_lit":"9fbd69","flower":"d36a88","coffee":"51403a","saffron":"dc9c41",
}


def stave_wall(g,x,y,z,w,d,h):
    g.box(x,y,z,w,d,h,"pinewood")
    for side in (-1,1):
        for i in range(max(2,round(d/.22))):
            py=y+(i+.5)*d/max(2,round(d/.22))-d/2
            face(g,[(x+side*(w/2+.003),py-.018,z),(x+side*(w/2+.009),py+.014,z),
                    (x+side*(w/2+.009),py+.014,z+h),(x+side*(w/2+.003),py-.018,z+h)],
                 "oak",(side,0,0))
        for i in range(max(2,round(w/.22))):
            px=x+(i+.5)*w/max(2,round(w/.22))-w/2
            face(g,[(px-.014,y+side*(d/2+.003),z),(px+.015,y+side*(d/2+.009),z),
                    (px+.015,y+side*(d/2+.009),z+h),(px-.014,y+side*(d/2+.003),z+h)],
                 "oak",(0,side,0))


def dragon(g,x,y,z,scale,sign):
    # The hooked jaw, undercut muzzle, mane, eye and ears create the raised
    # carved silhouette of a dragon when the gable is seen edge-on.
    shape=[(-.03,-.04),(.075,.015),(.125,.105),(.10,.24),(.05,.335),
           (.14,.305),(.22,.34),(.315,.315),(.395,.258),(.372,.224),
           (.292,.244),(.33,.19),(.262,.197),(.204,.244),(.167,.208),
           (.193,.096),(.135,-.015),(.067,-.06)]
    half=.040*scale
    def point(dx,u,v):
        return (x+dx,y+sign*(u*.73-.095)*scale,z+v*scale*1.18)
    g.rings([[point(dx,u,v) for u,v in shape] for dx in (-half,half)],"oak")
    g.stick(point(0,.18,.30),point(0,.067,.403),.055*scale,"brass",end_width=.013*scale,n=5)
    for s in (-1,1):
        path=[point(s*(half+.003),u,v) for u,v in
              ((.025,-.002),(.103,.07),(.148,.14),(.142,.22),(.182,.27),(.29,.283),(.35,.255))]
        tube(g,path,.012*scale,"brass",4)
        g.stick(point(s*half,.245,.287),point(s*(half+.013*scale),.245,.287),
                .033*scale,"brass",n=7)


def gable_trim(g,a,x,y,z,w,rise,sign,scale=1):
    depth=y+sign*.037
    for side in (-1,1):
        p0=(x+side*w*.50,depth,z)
        p1=(x,depth,z+rise)
        g.stick(p0,p1,.095*scale,"oak")
        g.stick((p0[0],depth+sign*.035,z+.023),(x,depth+sign*.035,z+rise+.023),.033*scale,"brass")
    # A painted relief fills the centre of the triangular knotwork panel.
    if sign<0:
        tri=[(x-w*.22,depth-.007,z+.07*scale),(x+w*.22,depth-.007,z+.07*scale),
             (x,depth-.007,z+rise*.60)]
        a.surface("knot",tri,[(0,0),(1,0),(.5,1)])
    dragon(g,x,depth,z+rise+.035,scale,sign)


def longhall(g,a):
    tile_base(g,4,"grass","slate")
    terrace(g,0,.0,.09,3.19,3.23,.20,"stone")
    terrace(g,0,.0,.28,3.11,3.13,.073,"lightstone")
    stave_wall(g,0,.11,.35,2.00,2.37,1.0)
    for x in (-1.38,1.38):
        archrow(g,x,.05,.35,4,.68,.46,.14,side=True,dark=True)
    for x in (-1.12,1.12):
        archrow(g,x,-1.32,.35,1,.61,.48,.14,dark=True)
    roof(g,a,0,.08,.99,3.30,2.98,.95,"shingle",3,8)
    stave_wall(g,0,.13,1.40,1.57,1.66,.52)
    roof(g,a,0,.13,1.80,2.00,2.02,.73,"shingle",3,6)
    for sign in (-1,1):
        gable_trim(g,a,0,.13+sign*1.01,1.80,1.99,.73,sign,.83)
    stave_wall(g,0,.14,2.27,.72,.76,.48)
    roof(g,a,0,.14,2.65,1.02,1.00,.61,"shingle",2,4)
    for sign in (-1,1):
        gable_trim(g,a,0,.14+sign*.5,2.65,.99,.61,sign,.70)
    # An open projecting porch carries its own ridge and a lit outdoor hearth.
    for x in (-.52,.52):
        g.pillar(x,-1.48,.35,.085,.073,.76,"pinewood",8)
        for z in (.36,.95):
            g.pillar(x,-1.48,z,.107,.103,.08,"oak",8)
    roof(g,a,0,-1.15,1.05,1.42,1.04,.66,"shingle",2,4)
    gable_trim(g,a,0,-1.67,1.05,1.42,.66,-1,.90)
    doorway(g,0,-1.082,.36,.46,.63)
    stair(g,0,-1.86,.091,1.04,3,.115,.083)
    for x in (-.86,.86):
        banner(g,x,-1.425,.96,.28,.47)
    for x,y in [(1.58,-1.18),(-1.46,-1.51)]:
        brazier(g,x,y,.09)
        for dx,dy,h in [(-.055,.012,.15),(.034,-.025,.17),(0,.028,.222)]:
            g.stick((x+dx,y+dy,.298),(x+dx+.021,y+dy-.012,.298+h),.085,
                    "ember" if dx else "saffron",end_width=.006,n=5)
    add_socket("SOCKET_RALLY",(0,-1.82,.13))


def roundshield(g,x,y,z,r,side=False):
    n=12
    def p(u,v,h):
        return (x-v,y+u,z+h) if side else (x+u,y+v,z+h)
    outer=[p(r*math.cos(i*math.tau/n),0,r*math.sin(i*math.tau/n)) for i in range(n)]
    g.rings([outer,[p(r*math.cos(i*math.tau/n),.045,r*math.sin(i*math.tau/n)) for i in range(n)]],"brass")
    for j in range(n):
        a,b=math.tau*j/n,math.tau*(j+1)/n
        face(g,[p(0,-.004,0),p(.86*r*math.cos(a),-.004,.86*r*math.sin(a)),
                p(.86*r*math.cos(b),-.004,.86*r*math.sin(b))],
             "team" if j//3%2==0 else "oxblood",(1,0,0) if side else (0,-1,0))
    g.stick(p(0,-.012,0),p(0,-.055,0),r*.42,"iron",end_width=r*.23,n=7)


def nordic_house(g,a):
    tile_base(g,2,"grass","soil")
    terrace(g,-.07,.045,.09,1.42,1.46,.17,"stone")
    x,y=-.025,-.017
    for i in range(5):
        z=.29+i*.128
        for s in (-1,1):
            g.stick((x-.675,y+s*.593,z),(x+.675,y+s*.593,z),.174,"oak" if i%3==1 else "wood",n=7)
            g.stick((x+s*.588,y-.70,z+.046),(x+s*.588,y+.70,z+.046),.150,"pinewood",n=7)
    roof(g,a,x,y,.927,1.59,1.44,.76,"sod",3,7)
    for sign in (-1,1):
        gable_trim(g,a,x,y+sign*.72,.927,1.59,.76,sign,.68)
    art_y=y-.7-.01
    g.box(x,art_y,.26,.46,.07,.65,"oak")
    a.wall("door",x,art_y-.041,.274,.32,.59)
    a.wall("weave",x,art_y-.041,.844,.48,.09)
    for sx in (-1,1):
        roundshield(g,x+sx*.46,y-.694,.66,.135)
    roundshield(g,x+.70,.17,.60,.15,side=True)
    stair(g,x,-.87,.091,.47,2,.09,.078)
    g.box(.37,.42,1.14,.24,.25,.63,"stone")
    g.bevel_box(.37,.42,1.74,.28,.30,.07,"slate",.017)
    for i,(py,level) in enumerate(((.06,.16),(.245,.16),(.42,.16),(.15,.25),(.33,.25))):
        g.stick((.68,py,level),(.882,py,level),.13,"oak" if i%2 else "pinewood",n=7)
    # Silhouetted grass tussocks sprout where the roof's turf breaks at its eaves.
    rng=random.Random(606)
    for _ in range(97):
        s=rng.choice((-1,1)); t=rng.uniform(.04,.98); py=y+rng.uniform(-.69,.69)
        px=x+s*.795*t; z=.927+.76*(1-t)+.055
        for dx,dy,h in [(-.031,.012,.044),(.024,-.014,.060)]:
            face(g,[(px-.011,py,z),(px+.011,py,z),(px+dx,py+dy,z+h*rng.uniform(.70,1.42))],
                 rng.choice(("grass","lichen","leaf_lit")),(s,-1,1))
    barrel(g,-.69,-.62,.09,.10,.22)

def basilica_dome(g,x,y,z,r,h,small=False):
    sectors=16 if not small else 10
    levels=[0,.20,.39,.57,.73,.87,.96,.997] if not small else [0,.40,.72,.91,.995]
    def point(a,lat,offset=0):
        b=lat*math.pi*.5
        return (x+(r+offset)*math.cos(b)*math.cos(a),
                y+(r+offset)*math.cos(b)*math.sin(a),z+(h+offset)*math.sin(b))
    for idx,(lat,end) in enumerate(zip(levels,levels[1:])):
        for i in range(sectors):
            a,b=math.tau*i/sectors,math.tau*(i+1)/sectors
            out=(math.cos((a+b)/2),math.sin((a+b)/2),1)
            face(g,[point(a,lat),point(b,lat),point(b,end),point(a,end)],
                 ("tile","red","tile","ember","red")[(3*i+7*idx)%5],out)
            # Narrow glazed tile lips follow each parallel of latitude.
            if not small:
                face(g,[point(a,lat,.018),point(b,lat,.018),point(b,lat+.020,.01),point(a,lat+.020,.01)],
                     "tile",out)
    for i in range(0,sectors,2):
        theta=math.tau*i/sectors
        # Dome ribs are a peaked terracotta section. Their underside is
        # laid against the tile vault right up to the foot of the finial.
        for lo,hi in zip(levels,levels[1:]):
            for side in (-1,1):
                face(g,[point(theta+side*.026,lo,.011),point(theta,lo,.031),
                        point(theta,hi,.031),point(theta+side*.026,hi,.011)],
                     "red" if side>0 else "tile",(math.cos(theta),math.sin(theta),1))
    g.pillar(x,y,z-.032,r*1.03,r*1.025,.075,"lightstone",sectors)
    g.pillar(x,y,z+h-.03,.042,.026,.13,"brass",7)
    if not small:
        g.stick((x-.13,y,z+h+.14),(x+.13,y,z+h+.14),.039,"brass",n=5)
        g.stick((x,y,z+h+.04),(x,y,z+h+.26),.048,"brass",end_width=.038,n=5)


def drum_lights(g,art,x,y,z,r,h,n=12):
    # Each drum window is recessed in its own thick brick reveal; the back
    # painting fits its arched crown and can be seen between the mouldings.
    g.pillar(x,y,z,r,r,h,"limestone",n,angle=math.pi/n)
    for i in range(n):
        ang=math.tau*i/n
        radial=Vector((math.cos(ang),math.sin(ang),0))
        tang=Vector((-math.sin(ang),math.cos(ang),0))
        origin=Vector((x,y,z))+radial*(r*math.cos(math.pi/n)+.008)
        w=r*.22
        def p(u,v,out=0):
            return origin+tang*u+radial*out+Vector((0,0,v))
        outline=[(-w*.5,.04),(w*.5,.04),(w*.5,h*.64),
                 (w*.35,h*.82),(0,h*.92),(-w*.35,h*.82),(-w*.5,h*.64)]
        art.surface("tracery",[p(u,v) for u,v in outline],
                    [(u/w+.5,(v-.04)/(h*.92-.04)) for u,v in outline])
        for sign in (-1,1):
            u=sign*w*.63
            face(g,[p(u-.012,.023,.008),p(u+.012,.023,.008),p(u+.012,h*.66,.008),p(u-.012,h*.66,.008)],
                 "lightstone",radial)
    g.pillar(x,y,z+.005,r*1.035,r*1.035,.045,"red",n)
    g.pillar(x,y,z+h-.032,r*1.045,r*1.045,.050,"lightstone",n)


def byzantine_palace(g,a):
    tile_base(g,4,"paving","stone")
    terrace(g,0,.04,.09,3.24,3.21,.19,"stone")
    terrace(g,0,.04,.27,3.13,3.11,.082,"lightstone")
    stair(g,0,-1.86,.09,1.42,3,.113,.084)
    # The nave sits behind free-standing galleries on two floors.
    g.box(-.09,.18,.348,2.16,2.06,1.53,"limestone")
    g.box(-.09,.17,.37,2.19,2.08,.10,"red")
    doorway(g,-.16,-.875,.36,.55,.65)
    for i in (-1,1):
        a.wall("lattice",-.16+i*.61,-.87,.50,.24,.47)
    archrow(g,0,-1.40,.35,3,.87,.33,.17)
    archrow(g,1.42,-.04,.35,3,.85,.32,.15,side=True)
    g.box(0,-1.15,1.17,2.84,.66,.14,"limestone")
    g.box(1.14,0,1.17,.68,2.81,.14,"limestone")
    g.box(0,-1.17,1.245,2.86,.65,.045,"red")
    g.box(1.16,0,1.245,.65,2.84,.045,"red")
    archrow(g,-.02,-1.36,1.30,5,.52,.245,.12)
    archrow(g,1.39,-.05,1.30,5,.51,.23,.125,side=True)
    # Low terracotta gallery rooves wrap the nave and form the spring of the great dome.
    roof(g,a,.0,-1.08,1.84,2.92,.73,.16,"tile",2,8,hip=.75)
    for j in range(9):
        y0=-1.37+j*.297
        y1=y0+.294
        a.surface("tile",[(1.54,y0,1.84),(1.54,y1,1.84),(.87,y1,2.025),(.87,y0,2.025)])
    g.stick((1.54,-1.38,1.82),(1.54,1.31,1.82),.072,"red")
    for i in (-1,1):
        sx=i*1.10
        g.box(sx,.59,.35,.66,1.23,1.32,"limestone")
        drum_lights(g,a,sx,.63,1.62,.45,.21,8)
        basilica_dome(g,sx,.63,1.83,.51,.31,small=True)
    drum_lights(g,a,-.08,.24,1.88,.91,.42,16)
    basilica_dome(g,-.08,.24,2.30,.996,.73)
    for s in (-1,1):
        banner(g,s*1.17,-1.51,1.14,.32,.58)
    # Purple-and-gold mosaic fills a raised pediment above the gallery.
    front=-1.55
    g.front([(-.78,1.82),(.78,1.82),(0,2.20)],front,.25,"brass")
    a.surface("tympanum",[(-.72,front-.002,1.849),(.72,front-.002,1.849),(0,front-.002,2.16)],
              [(0,0),(1,0),(.5,1)])
    for s in (-1,1):
        g.stick((s*.83,front-.015,1.826),(0,front-.015,2.22),.052,"lightstone")
    vase(g,1.56,-1.58,.09,.117,.215,"enamel")
    vase(g,-1.54,-1.49,.09,.124,.232,"red")
    add_socket("SOCKET_RALLY",(0,-1.85,.13))


def byzantine_house(g,a):
    tile_base(g,2,"paving","adobe")
    x,y=-.08,.20
    terrace(g,x,y,.09,1.43,1.13,.11,"stone")
    g.box(x,y,.19,1.19,.87,1.18,"limestone")
    g.box(x,y,.20,1.22,.90,.10,"red")
    for z in (.64,1.09):
        for sx in (-.42,.27):
            a.wall("lattice",sx,-.242,z,.18,.25)
        a.wall("tracery",.526,.23,z,.23,.26,side=True)
    g.front([(x-.59,1.36),(x+.59,1.36),(x,1.70)],y-.44,.87,"limestone")
    roof(g,a,x,y,1.37,1.46,1.27,.38,"tile",3,8)
    for z in (.13,.70):
        archrow(g,x,-.581,z,3,.414,.30,.101)
    g.box(x,-.37,.63,1.42,.57,.105,"lightstone")
    g.box(x,-.39,.70,1.39,.55,.052,"red")
    # Single pitched sloping clay roof protects the arcaded balcony only.
    for i in range(7):
        left=x-.68+i*.193; right=left+.188
        a.surface("tile",[(left,-.67,1.267),(right,-.67,1.267),
                         (right,-.17,1.45),(left,-.17,1.45)])
    g.stick((x-.72,-.67,1.26),(x+.72,-.67,1.26),.059,"red")
    for i in range(3):
        bx=x-.40+i*.39
        g.box(bx,-.653,.72,.27,.10,.056,"oak")
        a.wall("flower",bx,-.708,.73,.30,.075)
    rng=random.Random(1477)
    for i in range(34):
        t=i/33
        bx=x-.58+t*.98
        bz=.74-.125*math.sin(t*math.pi*3)**2+rng.uniform(-.023,.026)
        face(g,[(bx-.027,-.711,bz),(bx+.006,-.722,bz+.025),(bx+.040,-.714,bz+.016),
                (bx+.012,-.724,bz-.015)],"leaf" if i%3 else "leaf_lit",(0,-1,1))
        if i%3!=1:
            front_disc(g,bx+.010,-.731,bz+.008,.021,"flower" if i%4 else "wine",5)
    for sx in (-.66,.62):
        vase(g,sx,-.68,.093,.111,.188,"tile")
        shrub(g,sx,-.68,.258,.35,"flower")
    g.box(.37,.50,1.42,.18,.19,.32,"limestone")
    g.box(.37,.50,1.71,.23,.24,.055,"tile")
    banner(g,.62,-.25,.96,.19,.35)
    for sx in (-.41,.31):
        banner(g,sx,-.648,.752,.20,.23)


def square_rings(g,x,y,z,w,d,ht,shrink,tag):
    def row(a,b,h):
        cut=min(a,b)*.055
        return [(x+u,y+v,h) for u,v in [(-a+cut,-b),(a-cut,-b),(a,-b+cut),(a,b-cut),
                                          (a-cut,b),(-a+cut,b),(-a,b-cut),(-a,-b+cut)]]
    g.rings([row(w/2,d/2,z),row(w/2-shrink,d/2-shrink,z+ht)],tag)


def solar_badge(g,a,x,y,z,r):
    front_disc(g,x,y,z,r*1.11,"brass",18)
    for i in range(16):
        ang=math.tau*i/16+.08
        dx,dz=math.cos(ang),math.sin(ang)
        ux,uz=-dz,dx
        length=r*(1.70 if i%2==0 else 1.47)
        g.front([(x+r*(dx-.10*ux),z+r*(dz-.10*uz)),(x+length*dx,z+length*dz),
                 (x+r*(dx+.10*ux),z+r*(dz+.10*uz))],y+.002,.023,"brass")
    points=[(math.cos(i*math.tau/20),math.sin(i*math.tau/20)) for i in range(20)]
    a.surface("sun",[(x+r*dx,y-.005,z+r*dz) for dx,dz in points],
              [(.5+.5*dx,.5+.5*dz) for dx,dz in points])


def batter_blocks(g,x,y,z,w,d,h,shrink,row,dark=False):
    """Individual chipped, sloping faces with narrow dark recessed joints."""
    for side in range(4):
        span=(w if side%2==0 else d)*.87
        extent=(d if side%2==0 else w)/2
        count=max(3,round(span/(.29 if dark else .33)))
        def p(u,lev):
            ext=extent-shrink*(lev/h)+.011
            xx,yy=((u,-ext),(ext,u),(-u,ext),(-ext,-u))[side]
            return (x+xx,y+yy,z+lev)
        for j in range(count):
            lo=(j/count-.5)*span+.008
            hi=((j+1)/count-.5)*span-.008
            low=.014+.002*((j+row)%3)
            high=h-.012
            pts=[p(lo+.009,low),p(hi-.012,low),p(hi,low+.020),p(hi,high-.023),
                 p(hi-.014,high),p(lo+.010,high),p(lo,high-.018),p(lo,low+.012)]
            tags=("basalt","iron","slate","basalt") if dark else ("limestone","lightstone","sand","limestone")
            face(g,pts,tags[(row*7+j*3+side)%4],
                 [(0,-1,.2),(1,0,.2),(0,1,.2),(-1,0,.2)][side])


def sun_temple(g,a):
    tile_base(g,4,"grass","stone")
    x,y=0,.17
    bottom=.091
    for i in range(5):
        w=3.37-i*.36
        d=2.99-i*.30
        z=bottom+i*.263
        square_rings(g,x,y,z,w,d,.22,.078,"limestone" if i%2==0 else "sand")
        batter_blocks(g,x,y,z,w,d,.22,.078,i)
        terrace(g,x,y,z+.20,w-.095,d-.095,.067,"lightstone" if i%2 else "stone")
        for s in (-1,1):
            # Atlantean serpent friezes wrap along the two visible approaches.
            py=y-(d-.12)/2
            px=s*(.50+(w-2.03)*.23)
            width=.53 if i<3 else .29
            a.surface("snake",[(px-width/2,y-d/2-.011,z+.025),(px+width/2,y-d/2-.011,z+.025),
                              (px+width/2,y-d/2+.033,z+.180),(px-width/2,y-d/2+.033,z+.180)])
        for v in (-.23,.23):
            yy=y+v*d
            a.surface("snake",[(w/2+.012,yy-width/2,z+.025),(w/2+.012,yy+width/2,z+.025),
                              (w/2-.032,yy+width/2,z+.18),(w/2-.032,yy-width/2,z+.18)])
    top=bottom+5*.263
    # Gold, charcoal and turquoise make the shrine read above the limestone tiers.
    square_rings(g,x,y+.04,top,1.55,1.29,.67,.155,"basalt")
    for row in range(4):
        level=top+.142*row
        w=1.575-.065*row; d=1.33-.064*row
        terrace(g,x,y+.04,level,w,d,.060,"basalt")
        batter_blocks(g,x,y+.04,level+.038,w-.025,d-.025,.115,.034,row,True)
    square_rings(g,x,y+.04,top+.66,1.11,.87,.25,.087,"basalt")
    terrace(g,x,y+.04,top+.894,.995,.74,.065,"basalt")
    front=y-.637
    g.box(0,front,top+.021,.505,.060,.59,"dark")
    g.box(0,front-.042,top+.025,.274,.034,.49,"coffee")
    for s in (-1,1):
        g.box(s*.276,front-.052,top+.024,.073,.076,.62,"brass")
        g.box(s*.270,front-.043,top+.020,.042,.08,.54,"oxblood")
    solar_badge(g,a,0,front-.087,top+.782,.196)
    # Ascend from the foot of the pyramid to a stone landing. Inclined
    # balustrades flank sixteen distinct, fully walkable-looking treads.
    start=-1.79
    distance=front-start+.085
    count=16
    stair(g,0,start,bottom,.76,count,distance/count,(top-bottom)/count)
    for s in (-1,1):
        px=s*.428
        g.stick((px,start,bottom+.098),(px,front+.05,top+.108),.108,"lightstone")
        for u in (0,.34,.69,1):
            py=start+(distance-.045)*u; level=bottom+(top-bottom)*u
            g.box(px,py,level+.003,.132,.12,.108,"stone")
    # Standards are mounted aside the staircase and visible at game scale.
    for s in (-1,1):
        px=s*.805; py=-.29
        g.pillar(px,py,top-.09,.038,.029,.93,"wood",6)
        g.pillar(px,py,top+.82,.071,.027,.10,"brass",6)
        banner(g,px+s*.088,py-.013,top+.78,.34,.51)
        brazier(g,s*.59,-.54,top+.005)
        for k in (-1,0,1):
            g.stick((s*.59+k*.038,-.54,top+.218),(s*.59+k*.048,-.535,top+.34+(k==0)*.06),
                    .076,"ember" if k else "saffron",end_width=.004,n=5)
    add_socket("SOCKET_RALLY",(0,-1.84,.13))


def sun_house(g,a):
    tile_base(g,2,"paving","soil")
    x,y=0,.13
    square_rings(g,x,y,.09,1.60,1.28,.22,.075,"stone")
    terrace(g,x,y,.30,1.49,1.17,.073,"lightstone")
    g.box(x,y,.37,1.27,.95,.64,"adobe")
    for i in (-1,1):
        g.box(i*.505,-.357,.535,.153,.038,.199,"coffee")
        g.box(i*.505,-.38,.53,.173,.045,.04,"lightstone")
    for i in (-.09,.31):
        g.box(.644,i,.55,.022,.165,.177,"coffee")
    g.box(0,-.353,.372,.38,.06,.49,"dark")
    for s in (-1,1):
        g.box(s*.230,-.444,.371,.131,.21,.48,"enamel")
        a.wall("glyph",s*.230,-.552,.387,.114,.428)
    g.box(0,-.451,.80,.67,.23,.146,"enamel")
    a.wall("lintel",0,-.568,.805,.631,.134)
    for s in (-1,1):
        a.wall("weave",s*.46,-.365,.374,.30,.108)
        a.wall("weave",.639,y+s*.245,.376,.44,.107,side=True)
    roof(g,a,0,y,.993,1.62,1.47,.54,"thatch",4,7,hip=.64)
    for i in range(6):
        py=y-.25+i*.10
        g.stick((-.053,py,1.557),(.053,py,1.557),.044,"linen",n=5)
    stair(g,0,-.86,.091,.65,4,.121,.07)
    vase(g,.66,-.57,.094,.093,.181,"tile")
    vase(g,-.63,-.52,.094,.106,.198,"enamel")
    # Hand-woven suspended cloth panels shade the side windows.
    for py in (-.11,.30):
        g.box(.65,py,.84,.059,.246,.036,"wood")
        face(g,[(.69,py-.12,.854),(.69,py+.12,.854),(.76,py+.12,.70),(.76,py-.12,.70)],"team",(1,0,1))
        g.box(.757,py,.69,.023,.244,.028,"brass")


STYLES = {
    "nordic_viking": (longhall,nordic_house),
    "byzantine_med": (byzantine_palace,byzantine_house),
    "meso_sun": (sun_temple,sun_house),
}


def build(outdir):
    outdir.mkdir(parents=True,exist_ok=True)
    for style,builders in STYLES.items():
        for building,fn in zip(("town_center","house"),builders):
            name=f"{building}_{style}_dark"
            reset_scene()
            g,a=CourtMesh(),Frescoes(style)
            fn(g,a)
            g.remove_buried_faces()
            obj=g.object(name,palette(PIGMENTS),ao=True)
            apply_architectural_paint(obj,g.materials)
            a.finish()
            export_glb(str(outdir/(name+".glb")),export_vertex_color="ACTIVE")


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--outdir",type=Path,required=True)
    build(parser.parse_args(sys.argv[sys.argv.index("--")+1:]).outdir.resolve())
