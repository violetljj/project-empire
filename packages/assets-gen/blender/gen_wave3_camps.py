"""Two working yards: a framed sawpit and a windlass above a timber-lined shaft."""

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
from hero_royal import lamp
from pbr_craft import finish_pbr
from royal_masonry import clipped, spun


PAINT = TIMBER | {
    'grass': ('7b805a','earth'), 'peat': ('51463e','earth'), 'shaft': ('312e2c','stone'),
    'sapwood': ('d0b082','endgrain'), 'growth': ('a07c54','endgrain'),
    'chips': ('c69e62','wood'), 'shakes': ('987c5c','shingle'), 'shake_dark': ('806a51','shingle'),
    'shake_lit': ('ab916d','shingle'), 'slate': ('69737b','granite'), 'vein': ('b3b5a9','marble'),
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


def shake_gable(g,cx,cy,eave,w,d,rise,rows,cols):
    """Split cedar shakes: feathered lap, three unequal fingers and a vaulted grain ridge."""
    rng=Random(617)
    for side in (-1,1):
        def pt(t,y,relief):
            return (cx+side*w*.5*t,y,eave+(1-t)*rise+relief)
        edge=[pt(t,cy+d*u,0) for t,u in ((0,-.5),(1,-.5),(1,.5),(0,.5))]
        g.rings([[(x,y,z-.028) for x,y,z in edge],edge],'wood')
        for row in range(rows):
            bounds=[0]+[(i+.5*(row%2))/cols for i in range(cols) if i+.5*(row%2)>0]+[1]
            for a,b in zip(bounds,bounds[1:]):
                y0=cy+d*(a-.5)+.0005
                y1=cy+d*(b-.5)-.0005
                head=row/rows
                toe=(row+1)/rows+rng.uniform(-.006,.012)
                color=rng.choice(('shakes','shakes','shakes','shake_dark','shake_lit'))
                splits=(0,.35,.63,1)
                ends=[toe+rng.uniform(-.004,.012) for _ in splits]
                pts=[]
                for t,h in ((head,.004),((head+toe)*.5,.016),(toe,.028)):
                    for i,s in enumerate(splits):
                        level=h+(.004 if i==1 else 0)
                        pts.append(pt(ends[i] if t==toe else t,y0+(y1-y0)*s,level))
                pts += [pt(t,y0+(y1-y0)*s,.011) for s,t in zip(splits,ends)]
                faces=[(r*4+k,r*4+k+1,r*4+k+5,r*4+k+4) for r in range(3) for k in range(3)]
                g.solid(pts,faces,[color]*6+['shake_dark']*3)
                # Two longitudinal grain ridges peter out before the upper edge of each shake.
                for frac in (.24,.71):
                    y=y0+(y1-y0)*frac
                    width=(y1-y0)*rng.uniform(.022,.043)
                    stripe=[pt(t,y+offset,h+v) for t,h in
                            ((head+.019,.010),(head*.41+toe*.59,.023),(toe-.005,.031))
                            for offset,v in ((-width,0),(0,.003),(width,0))]
                    g.solid(stripe,[(0,1,4,3),(1,2,5,4),(3,4,7,6),(4,5,8,7)],color)
        for end in (-1,1):
            y=cy+d*.50*end
            hewn_log(g,pt(0,y,-.028),pt(1,y,-.028),.056,.048,8)
    hewn_log(g,(cx,cy-d*.52,eave+rise+.033),(cx,cy+d*.52,eave+rise+.033),.078,.073,10)


def plank_rack(g,x,y,z,w,length,layers):
    """Crossed stickers separate the waney edges of the drying boards."""
    for layer in range(layers):
        level=z+layer*.059
        for cross in (-.36,.35):
            g.box(x,y+cross*length,level,w+.042,.042,.020,'adze')
        for col in range(3):
            xx=x+(col-1)*w/3
            reach=length*(.955+.029*cos(layer*2.5+col))
            g.bevel_box(xx,y,level+.019,w/3-.006,reach,.035,
                        ('adze','split','pale')[(col+layer)%3],.005)
    for end in (-.45,.45):
        for s in (-1,1):
            hewn_log(g,(x+s*w*.57,y+end*length,z),(x+s*w*.57,y+end*length,z+layers*.059+.08),
                     .032,.026,6)


def lapped_frame(g,x,y,eave,span,rise):
    for s in (-1,1):
        px=x+s*span/2
        hewn_log(g,(px,y,.084),(px,y,eave+.015),.087,.079,8)
        hewn_log(g,(px,y,eave-.285),(px-s*.216,y,eave-.024),.060,.056,7)
        hewn_log(g,(px+s*.07,y,eave-.026),(x,y,eave+rise-.044),.071,.065,7)
    hewn_log(g,(x-span*.58,y,eave-.035),(x+span*.58,y,eave-.035),.086,.078,8)
    hewn_log(g,(x,y,eave-.035),(x,y,eave+rise-.035),.06,.054,7)
    for px in (x-span*.5,x,x+span*.5):
        g.stick((px,y-.041,eave-.039),(px,y-.050,eave-.039),.029,'pale',n=8)


def lumber(g):
    plot(g,2)
    for y in (-.49,.11,.68):
        lapped_frame(g,-.106,y,.89,1.10,.39)
    for side in (-1,1):
        x=-.106+side*.55
        hewn_log(g,(x,-.61,.899),(x,.77,.899),.071,.061,9)
    shake_gable(g,-.106,.09,.89,1.35,1.47,.42,7,24)
    plank_rack(g,.701,.28,.084,.238,.92,7)
    plank_rack(g,-.737,.11,.084,.193,.92,5)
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
    lamp(g,-.608,-.457,.716)
    breeze(g,.448,-.504,.75,.182,.127)


def rock(g,rng,x,y,z,w,d,h,top,veined=False):
    footprint=[(-.52,-.28),(-.30,-.51),(.23,-.49),(.47,-.25),(.51,.23),(.14,.49),(-.42,.40)]
    xy=[(a*w*rng.uniform(.88,1.07),b*d*rng.uniform(.91,1.06)) for a,b in footprint]
    rings=[]
    for t,k in ((0,.90),(.16,1),(.60,.92),(.64,.91),(1,.65)):
        rings.append([(x+a*k+.022*t,y+b*k+.033*t,z+t*(h+.15*a+.08*b)) for a,b in xy])
    colors=['schist']+['schist']*7+['slate']*7+[('vein' if veined else 'granite')]*7+[top]*7+[top]
    g.rings(rings,colors)


def winding_wheel(g,x,y,z):
    """A laminated oak handwheel with pegged felloes, iron strap and bored nave."""
    n=40
    for inner,outer,depth,material in ((.330,.381,.075,'adze'),(.381,.389,.073,'iron')):
        rings=[[(x+ox*depth,y+r*cos(i*tau/n),z+r*sin(i*tau/n)) for i in range(n)]
               for ox,r in ((-.5,inner),(-.5,outer),(.5,outer),(.5,inner))]
        faces=[(j*n+i,j*n+(i+1)%n,(j+1)%4*n+(i+1)%n,(j+1)%4*n+i)
               for j in range(4) for i in range(n)]
        g.solid(sum(rings,[]),faces,material)
    for i in range(10):
        a=tau*i/10
        gy,gz=cos(a),sin(a)
        hewn_log(g,(x,y+.060*gy,z+.060*gz),(x,y+.347*gy,z+.347*gz),.043,.031,7)
        g.stick((x+.037,y+.357*gy,z+.357*gz),(x+.047,y+.357*gy,z+.357*gz),
                .024,'iron',n=8)
    for ox,diam,width,mat in ((0,.146,.124,'pale'),(.063,.120,.027,'iron'),(.078,.079,.045,'wood')):
        g.stick((x+ox-width/2,y,z),(x+ox+width/2,y,z),diam,mat,n=16)


def drum_and_rope(g,x,y,z):
    for end in (-1,1):
        g.stick((x+end*.149,y,z),(x+end*.167,y,z),.171,'adze',n=18)
    g.stick((x-.142,y,z),(x+.142,y,z),.126,'wood',n=20)
    # One continuous coil wound on the barrel. Fluted cross sections pick up the light.
    loops=[]
    turns=12
    for step in range(16*turns+1):
        t=step/(turns*16)
        angle=t*tau*turns
        loops.append([(x+(t-.5)*.283+.0088*cos(j*tau/6),
                       y+(.07+.0088*sin(j*tau/6))*cos(angle),
                       z+(.07+.0088*sin(j*tau/6))*sin(angle)) for j in range(6)])
    g.rings(loops,'bast')
    g.stick((x,y-.068,z),(x,y-.068,.576),.017,'bast',n=8)
    spun(g,x,y-.068,[(.36,.067),(.375,.079),(.486,.086),(.50,.082)],12,['iron','split','iron'])
    g.pillar(x,y-.068,.487,.068,.068,.003,'peat',12)
    for s in (-1,1):
        g.stick((x+s*.075,y-.068,.489),(x+s*.028,y-.068,.563),.011,'iron',n=6)
    g.stick((x-.031,y-.068,.562),(x+.031,y-.068,.562),.017,'iron',n=7)


def sorting_hut(g):
    x,y=-.396,.156
    g.box(x,y,.085,.764,.848,.555,'peat')
    for row in range(7):
        z=.133+row*.077
        for s in (-1,1):
            hewn_log(g,(x+s*.386,y-.466,z),(x+s*.386,y+.457,z),.095,.089,8)
            hewn_log(g,(x-.42,y+s*.439,z),(x+.403,y+s*.439,z),.097,.090,8)
    for s in (-1,1):
        yy=y+.444*s
        g.front([(x-.39,.629),(x+.39,.629),(x,.998)],yy,.029,'wood')
        for j in range(9):
            dx=(j-4)*.080
            g.bevel_box(x+dx,yy+.017*s,.638,.078,.038,.335*(1-abs(dx)/.4),
                        'split' if j%3 else 'adze',.004)
        hewn_log(g,(x-.42,yy,.64),(x+.42,yy,.64),.078,.075,8)
    shake_gable(g,x,y,.649,.959,1.037,.405,6,20)
    fy=y-.491
    g.box(x+.101,fy,.088,.258,.038,.385,'shaft')
    for s in (-1,1):
        g.bevel_box(x+.101+s*.144,fy-.021,.082,.045,.064,.427,'wood',.005)
    for j in range(6):
        xx=x+.101+(j-2.5)*.056
        g.stick((xx,fy-.17,.485),(xx,fy+.03,.569),.064,'adze' if j%2 else 'split',n=4,squash=.42)
    g.box(x-.241,fy-.005,.384,.152,.048,.127,'shaft')
    for side in (-1,1):
        g.box(x-.241,fy-.032,.382+.129*(side>0),.185,.054,.020,'split')
    g.box(x-.241,fy-.032,.385,.021,.043,.129,'adze')
    lamp(g,x+.285,fy-.05,.452)


def mining(g):
    plot(g,2)
    sorting_hut(g)
    y=.07
    # The open shaft tapers inward through four crib courses to a shadowed floor.
    g.box(.395,y,.084,.446,.612,.009,'shaft')
    for layer in range(4):
        for s in (-1,1):
            g.bevel_box(.395+s*.232,y,.088+layer*.050,.045,.636,.047,'wood',.006)
            g.bevel_box(.395,y+s*.301,.088+layer*.050,.471,.044,.047,'adze',.006)
    for x in (.142,.654):
        for sign in (-1,1):
            bottom=(x,y+sign*.546,.085)
            top=(x,y+sign*.049,1.174)
            hewn_log(g,bottom,top,.094,.080,8)
            # The iron straps wrap the actual sloping legs.
            a=Vector(bottom).lerp(Vector(top),.34)
            b=Vector(bottom).lerp(Vector(top),.362)
            g.stick(a,b,.099,'iron',n=8)
        hewn_log(g,(x,y-.405,.384),(x,y+.405,.384),.073,.066,8)
        hewn_log(g,(x,y-.133,1.155),(x,y+.134,1.155),.106,.099,8)
    hewn_log(g,(.080,y,1.175),(.720,y,1.175),.086,.086,8)
    g.stick((.082,y,.886),(.792,y,.886),.081,'wood',n=12)
    winding_wheel(g,.705,y,.886)
    drum_and_rope(g,.396,y,.886)
    # A low sorting bench with broken, stratified ore and a bank of quarry spoil.
    rng=Random(7541)
    for end in (-1,1):
        for s in (-1,1):
            g.bevel_box(-.099+end*.272,-.665+s*.112,.08,.048,.052,.169,'wood',.008)
        g.bevel_box(-.099+end*.281,-.665,.250,.035,.283,.069,'split',.006)
        g.bevel_box(-.099,-.665+end*.139,.250,.586,.035,.069,'adze',.006)
    g.box(-.099,-.665,.235,.561,.251,.027,'wood')
    for i in range(24):
        rock(g,rng,-.333+(i%8)*.067,-.748+(i//8)*.070,.260,
             rng.uniform(.055,.088),rng.uniform(.057,.079),rng.uniform(.050,.084),
             'granite' if i%3 else 'schist',i%4==0)
    for i in range(30):
        xx=rng.uniform(.655,.811)
        yy=rng.uniform(-.43,.74)
        size=rng.uniform(.062,.159)
        rock(g,rng,xx,yy,.081,size,size*.89,size*.70,'granite',i%5==0)
    hewn_log(g,(.39,y,1.151),(.39,y,1.464),.032,.028,8)
    breeze(g,.39,y,1.457,.235,.111)


RECIPES=[('lumber_camp_dark',lumber),('mining_camp_dark',mining)]


def build_one(name,recipe):
    reset_scene()
    g=Joinery()
    recipe(g)
    colors={key:pigment for key,(pigment,_) in PAINT.items()}
    profiles={key:surface for key,(_,surface) in PAINT.items()} | {'team':'team'}
    obj=g.object(name,palette(colors),ao=True)
    finish_pbr(obj,[profiles[mat] for mat in g.materials],texture_size=1024)
    return obj


if __name__=='__main__':
    directory, only=generator_args()
    for name,recipe in selected_assets(RECIPES,only):
        build_one(name,recipe)
        export_glb(str(directory/(name+'.glb')),export_vertex_color='ACTIVE',export_tangents=True)
