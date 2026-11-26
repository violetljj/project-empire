"""Two working yards: a sawyer's shingled pentice and a lamp-lit, timbered drift."""

from math import cos, pi, sin, tau
from pathlib import Path
from random import Random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mathutils import Vector
from building_craft import Joinery, palette, plot
from common_utils import export_glb, reset_scene
from generator_cli import generator_args, selected_assets
from gen_wave2_timber import PAINT as TIMBER, breeze, hewn_log
from hero_ecology import crystal
from hero_royal import lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, spun


PAINT = TIMBER | {
    'grass': ('7b805a','earth'), 'peat': ('51463e','earth'), 'shaft': ('312e2c','stone'),
    'sapwood': ('d0b082','endgrain'), 'growth': ('a07c54','endgrain'),
    'chips': ('c69e62','wood'), 'shakes': ('958266','wood'), 'shake_dark': ('796a57','wood'),
    'shake_lit': ('ad9772','wood'), 'slate': ('69737b','granite'), 'vein': ('b3b5a9','marble'),
    'bullion': ('d6a049','gold'), 'honeygold': ('98682e','gold'), 'electrum': ('ebca78','gold'),
    'bronze': ('946d42','bronze'), 'glass': ('ffb24b','amber'), 'silver': ('9da9aa','armour'),
}


def shed_roof(g, x, y, width, depth, z, rise, rows, columns):
    """Hand-split shakes laid in staggered courses; their thin free tips curl separately."""
    def surface(u,v,lip=0):
        return (x+(u-.5)*width, y+(v-.5)*depth, z+v*rise+.026*cos(2*pi*u)*sin(pi*v)+lip)
    shell=[surface(u,v) for u,v in ((0,0),(1,0),(1,1),(0,1))]
    g.rings([[(a,b,c-.037) for a,b,c in shell],shell],'wood')
    for row in range(rows):
        offset=.5 if row%2 else 0
        for i in range(-1 if offset else 0,columns):
            left=max(0,(i+offset)/columns)+.001
            right=min(1,(i+1+offset)/columns)-.001
            mid=(left+right)/2
            v=row/rows
            nick=.024*sin(i*2.3+row*.61)
            top=min(1,(row+1.12)/rows)
            points=[surface(left,top,.008),surface(right,top,.008),
                    surface(right,v+nick,.034),surface(mid,v+nick-.022,.045),
                    surface(left,v+nick+.009,.030)]
            lower=[(a,b,c-.027) for a,b,c in points[2:]]
            g.solid(points+lower,[(0,4,3,2,1),(2,5,6,3),(3,6,7,4),(4,7,0),(1,5,2)],
                    [('shakes','shake_lit','shake_dark','shakes')[(i+row*3)%4],
                     'split','adze','wood','wood'])
    for u in (.05,.95):
        g.stick(surface(u,0,-.058),surface(u,1,-.058),.077,'wood')


def growth_rings(g, x, y, z, radius):
    """Eccentric heartwood bands and a radial check on the exposed saw-cut end."""
    for band,k in enumerate((.50,.75)):
        pts=[]
        for i in range(11):
            a=tau*i/10
            for offset in (0,.052):
                r=radius*(k+offset)*(1+.038*sin(a*3+.6*band))
                pts.append((x+radius*.05+r*cos(a),y,z+radius*.025+r*sin(a)))
        g.solid(pts,[(2*i,2*i+1,2*i+3,2*i+2) for i in range(10)],'growth')
    g.solid([(x+.07*radius,y-.001,z+.22*radius),(x+.22*radius,y-.001,z+.52*radius),
             (x+.48*radius,y-.001,z+.80*radius),(x+.185*radius,y-.001,z+.51*radius)],
            [(0,1,3),(1,2,3)],'peat')


def saw_log(g, x, y, z, length, radius):
    hewn_log(g,(x,y,z),(x+.013,y+length,z+.008),2*radius,radius*1.85)
    g.stick((x,y-.005,z),(x,y-.001,z),radius*1.77,'sapwood',n=10)
    growth_rings(g,x,y-.007,z,radius*.87)


def lumber(g):
    plot(g,2)
    for sx in (-.72,.52):
        for sy in (.08,.71):
            roof_height=.84+(sy-.08)*.60
            hewn_log(g,(sx,sy,.083),(sx+.019,sy,roof_height),.085,.071,7)
            g.stick((sx,sy,roof_height-.235),(sx+(.16 if sx<0 else -.16),sy,roof_height-.035),
                    .055,'adze')
    for y,z in ((.08,.84),(.71,1.215)):
        hewn_log(g,(-.82,y,z),(.62,y,z),.092,.092,7)
    for x in (-.72,.52):
        # Paired scarf pegs mark the joins of the front header and uprights.
        for offset in (-.026,.026):
            g.stick((x+offset,.035,.824),(x+offset,.021,.824),.026,'pale',n=6)
    shed_roof(g,-.09,.405,1.59,.83,.83,.49,4,9)
    # A partially enclosed back lets daylight through each bay of the pentice.
    for z in (.24,.45,.68):
        g.box(-.09,.70,z,1.28,.055,.105,'adze' if z==.45 else 'wood')
    for x in (-.50,.12):
        g.stick((x-.14,.675,.19),(x+.18,.675,.84),.061,'split')
    # A pair of skids raises the bark off the damp ground.
    for y in (-.47,.07):
        g.stick((-.79,y,.121),(-.16,y,.121),.079,'wood')
    for i,j in ((0,0),(1,0),(2,0),(0,1),(1,1),(0,2)):
        x=-.69+i*.191+j*.093
        z=.248+j*.161
        saw_log(g,x,-.68+.034*sin(i*2.4+j),z,.94-.055*(i%2),.096-.002*i)
    for y in (-.57,-.12):
        for s in (-1,1):
            g.stick((.25+s*.188,y,.085),(.25-s*.14,y,.52),.067,'adze')
    g.stick((.25,-.695,.30),(.25,-.037,.30),.053,'wood')
    saw_log(g,.25,-.73,.53,.78,.098)
    # The open frame of the stood-up buck saw exposes a steel ribbon and toothed edge.
    for x in (.02,.48):
        g.stick((x-.028,-.33,.508),(x+.02,-.33,.817),.039,'split',n=6)
    g.stick((.034,-.33,.692),(.495,-.33,.692),.037,'wood')
    g.stick((.043,-.33,.798),(.492,-.33,.798),.012,'bast',n=5)
    g.front([(.004,.536),(.484,.536),(.480,.578),(.010,.578)],-.35,.018,'silver')
    for j in range(12):
        x=.012+j*.038
        g.front([(x,.54),(x+.034,.54),(x+.009,.519)],-.35,.015,'iron')
    # A bright axe head and chips show the stump is an active chopping block.
    hewn_log(g,(.70,.023,.080),(.70,.023,.349),.315,.278,9)
    g.stick((.68,.02,.318),(.79,.14,.596),.027,'split',n=6)
    g.front([(.634,.337),(.652,.405),(.714,.420),(.744,.394),(.707,.377)],
            -.012,.052,'silver')
    for i in range(10):
        a=i*2.4+.25
        x,y=.69+.17*cos(a),.02+.17*sin(a)
        g.solid([(x-.027,y,.084),(x+.025,y+.004,.085),(x+.012,y+.019,.088),
                 (x-.003,y+.009,.101)],[(0,2,1),(0,1,3),(1,2,3),(2,0,3)],'chips')
    lamp(g,-.68,.004,.665)
    breeze(g,-.70,.60,1.50,.30,.14)
    hewn_log(g,(-.70,.60,.85),(-.70,.60,1.53),.038,.027,6)


def rock(g,rng,x,y,z,w,d,h,top,veined=False):
    footprint=[(-.52,-.28),(-.30,-.51),(.23,-.49),(.47,-.25),(.51,.23),(.14,.49),(-.42,.40)]
    xy=[(a*w*rng.uniform(.88,1.07),b*d*rng.uniform(.91,1.06)) for a,b in footprint]
    rings=[]
    for t,k in ((0,.90),(.16,1),(.60,.92),(.64,.91),(1,.65)):
        rings.append([(x+a*k+.022*t,y+b*k+.033*t,z+t*(h+.15*a+.08*b)) for a,b in xy])
    colors=['schist']+['schist']*7+['slate']*7+[('vein' if veined else 'granite')]*7+[top]*7+[top]
    g.rings(rings,colors)


def wheel(g,x,y,z,side):
    # Eight-spoked flanged wood wheels. Leave clear gaps between the spokes.
    for r1,r2,depth,mat in ((.087,.115,.035,'adze'),(.115,.127,.038,'iron')):
        pts=[(x+t*depth/2,y+r*cos(i*tau/12),z+r*sin(i*tau/12))
             for t,r in ((-1,r1),(-1,r2),(1,r2),(1,r1)) for i in range(12)]
        faces=[(12*j+i,12*j+(i+1)%12,12*((j+1)%4)+(i+1)%12,12*((j+1)%4)+i)
               for j in range(4) for i in range(12)]
        g.solid(pts,faces,mat)
    for i in range(4):
        a=i*pi/4
        c,s=.093*cos(a),.093*sin(a)
        g.stick((x,y+c,z+s),(x,y-c,z-s),.020,'split')
    g.stick((x-.027,y,z),(x+.027,y,z),.070,'adze',n=8)
    g.stick((x+side*.025,y,z),(x+side*.039,y,z),.044,'iron',n=6)


def ore_cart(g):
    y=-.45
    for dy in (-.139,.139):
        g.stick((-.244,y+dy,.269),(.244,y+dy,.269),.038,'iron')
        for side in (-1,1):
            wheel(g,side*.222,y+dy,.269,side)
    clipped(g,0,y,.267,.405,.45,.074,'wood',.027)
    def outline(z,t):
        return [(a*(.183+.062*t),y+b*(.196+.063*t),z)
                for a,b in ((-1,-1),(1,-1),(1,1),(-1,1))]
    # Open stave tub: the top rim surrounds embedded ore rather than a solid lid.
    for row in range(3):
        t=row/3
        lo=outline(.339+.207*t,t)
        hi=outline(.339+.207*(t+.31),t+.31)
        for i in range(4):
            j=(i+1)%4
            g.solid([lo[i],lo[j],hi[j],hi[i]],[(0,1,2,3)],('split','adze','wood')[(row+i)%3])
    for t in (.14,.91):
        lo,hi=outline(.339+t*.207,t+.062),outline(.359+t*.207,t+.073)
        for i in range(4):
            j=(i+1)%4
            g.solid([lo[i],lo[j],hi[j],hi[i]],[(0,1,2,3)],'iron')
    for i in range(4):
        g.stick(outline(.325,0)[i],outline(.556,1)[i],.026,'iron')
    rng=Random(804)
    g.rings([outline(.49,.76),outline(.524,.81)],'schist')
    for i in range(7):
        a=i*tau/6
        x,dy=(.126*cos(a),.13*sin(a)) if i<6 else (0,0)
        z=.506 if i<6 else .546
        rock(g,rng,x,y+dy,z,.145,.140,.085,'granite',i%2==0)
        if i in (0,2,4,6):
            crystal(g,Vector((x,y+dy,z+.044)),.090,.041,.52,a,5)


def mining(g):
    plot(g,2)
    rng=Random(662)
    # Leave the drift open between rock cheeks; the end wall is two frames deep.
    for side in (-1,1):
        rock(g,rng,side*.55,.38,.081,.55,.85,.46,'granite',True)
        rock(g,rng,side*.56,.39,.435,.48,.78,.33,'granite')
        rock(g,rng,side*.55,.48,.687,.40,.64,.23,'schist')
    rock(g,rng,.022,.65,.081,.94,.34,.94,'schist')
    g.front([(-.36,.081),(.36,.081),(.31,.66),(.20,.80),(-.25,.80),(-.34,.67)],
            .375,.05,'shaft')
    for y in (.00,.28):
        for side in (-1,1):
            hewn_log(g,(side*.424,y,.095),(side*.345,y,.818),.120,.103,7)
            g.stick((side*.39,y-.016,.579),(side*.227,y-.016,.814),.073,'split')
        hewn_log(g,(-.484,y,.819),(.486,y,.843),.143,.135,8)
    shed_roof(g,0,.30,1.10,.81,.884,.255,3,7)
    for i in range(8):
        y=-.825+i*.155
        g.box(0,y,.084,.578,.062,.036,'adze' if i%2 else 'wood')
    for side in (-1,1):
        g.box(side*.222,-.257,.12,.029,1.24,.022,'iron')
    ore_cart(g)
    # Miner's stave bucket, bail and pick laid crosswise over the rim.
    x,y=.675,-.26
    spun(g,x,y,[(.084,.074),(.099,.083),(.24,.106),(.253,.106)],9,['iron','split','iron'])
    g.pillar(x,y,.247,.091,.091,.008,'peat',9)
    g.stick((x-.015,y,.14),(x+.041,y+.016,.425),.022,'adze',n=6)
    g.front([(x-.07,.404),(x+.035,.449),(x+.118,.429),(x+.15,.399),(x+.058,.424),(x-.01,.423)],
            y,.025,'silver')
    for side in (-1,1):
        g.stick((x+side*.103,y,.235),(x+side*.052,y,.330),.011,'iron',n=5)
    g.stick((x-.052,y,.330),(x+.052,y,.330),.012,'iron',n=5)
    lamp(g,.407,-.144,.692)
    hewn_log(g,(-.60,.50,.78),(-.60,.50,1.422),.037,.027,6)
    breeze(g,-.60,.50,1.405,.32,.16)


RECIPES=[('lumber_camp_dark',lumber),('mining_camp_dark',mining)]


def build_one(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    colors={key:pigment for key,(pigment,_) in PAINT.items()}
    profiles={key:surface for key,(_,surface) in PAINT.items()} | {'team':'team'}
    obj=g.object(name,palette(colors),ao=True)
    finish_pbr(obj,[profiles[mat] for mat in g.materials])
    return obj


if __name__=='__main__':
    directory, only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build_one(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
